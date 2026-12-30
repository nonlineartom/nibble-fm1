// SPDX-License-Identifier: MPL-2.0
// Private, offline comparisons. This file is linked only into the
// optional Web Worker in Compare.html. No cartridge data is compiled in.
#include "nibble.h"
#include <Core/gb.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define EXPOSE(name) __attribute__((export_name(#name)))
enum { ROM_BYTES = 1 << 20, SAV_BYTES = 131072, RATE = 44100, LIMIT = 16 * RATE, WARM = 435 };
static uint8_t rom[ROM_BYTES], save[SAV_BYTES];
static NbProject song;
static NbEngine player;
static GB_gameboy_t *gb;
static uint32_t lcd[160 * 144];
static int16_t stereo[2][LIMIT * 2];
static int a, b, want, passed, booted, started[2], delay, origin;
static uint32_t strikes[4], writes, clock_frames;
enum { LOG_CAP = 32768 };
static int32_t log_data[LOG_CAP][2];

EXPOSE(buffer) void *buffer(int which) {
    switch (which) {
    case 0:
        return rom;
    case 1:
        return save;
    case 2:
        return &song;
    case 3:
        return stereo[0];
    case 4:
        return stereo[1];
    case 5:
        return strikes;
    case 6:
        return log_data;
    default:
        return NULL;
    }
}
EXPOSE(project) int project(int demo) {
    nb_init(&song, demo);
    return (int)sizeof(song);
}
EXPOSE(valid) int valid(void) {
    return nb_valid(&song);
}

// The worker supplies the exact verified program and a new, isolated save.
// A short, silent SM83 program sets up the display and hands over at $0100.
// Register values follow Pan Docs, "Console state after boot ROM hand-off".
// Unlike the report harness this needs no external boot binary or logo.
static void startup(int color) {
    uint8_t code[256] = {
        0x31, 0xfe, 0xff,       // LD SP,$fffe
        0x3e, 0x80, 0xe0, 0x26, // APU power
        0x3e, 0x77, 0xe0, 0x24, // full mixer levels
        0x3e, 0x11, 0xe0, 0x25, // pulse 1 on both sides
        0x3e, 0x08, 0xe0, 0x12, // zero volume, no envelope clock
        0x3e, 0xfc, 0xe0, 0x47, // BGP
        0x3e, 0x91, 0xe0, 0x40, // enable display
        // NR52 must already report PU1 active when the tracker starts.
        // Omitting this silent trigger changes the DMG tempo by 2.4%.
        0x3e, 0x80, 0xe0, 0x14, 0x01, color ? 0x80 : 0xb0, color ? 0x11 : 1, // load AF via stack
        0xc5, 0xf1, 0x01, color ? 0 : 0x13, 0, 0x11, color ? 0x56 : 0xd8, color ? 0xff : 0, 0x21,
        color ? 0x0d : 0x4d, color ? 0 : 1, 0xc3, 0xfe, 0x00, // jump to $00fe
        [254] = 0xe0, 0x50                                    // release boot mapping
    };
    GB_load_boot_rom_from_buffer(gb, code, sizeof code);
}
static uint32_t color_pixel(GB_gameboy_t *unused, uint8_t r, uint8_t g, uint8_t b) {
    (void)unused;
    return r | ((unsigned)g << 8) | ((unsigned)b << 16);
}
static void sound(GB_gameboy_t *unused, GB_sample_t *s) {
    (void)unused;
    if (!booted || a >= want)
        return;
    if (!started[0]) {
        delay++;
        return;
    }
    stereo[0][2 * a] = s->left;
    stereo[0][2 * a + 1] = s->right;
    a++;
}
static bool trace(GB_gameboy_t *unused, uint16_t addr, uint8_t value) {
    (void)unused;
    if (!booted || a >= want || addr < 0xff10 || addr > 0xff3f)
        return true;
    if (writes < LOG_CAP) {
        log_data[writes][0] = started[0] ? a : delay;
        log_data[writes][1] = ((addr & 255) << 8) | value;
    }
    writes++;
    if (value & 128) {
        int c = addr == 0xff14 ? 0 : addr == 0xff19 ? 1 : addr == 0xff1e ? 2 : addr == 0xff23 ? 3 : -1;
        if (c >= 0) {
            strikes[c]++;
            if (!started[0]) {
                // Preserve the pan, power and shape writes before the first trigger.
                for (uint32_t i = 0; i < writes && i < LOG_CAP; ++i)
                    log_data[i][0] -= delay;
                started[0] = 1;
            }
        }
    }
    return true;
}
void nb_out(uint8_t status, uint8_t note, uint8_t level) {
    (void)note;
    if ((status & 240) == 0x90 && level && !started[1]) {
        origin = (int)player.elapsed - 1;
        started[1] = 1;
    }
}

EXPOSE(begin) int begin(int color, int frames) {
    if (gb || frames < 1 || frames > LIMIT || !nb_valid(&song))
        return -1;
    song.timing = color ? TIMER_CGB : TIMER_DMG;
    song.amp = AMP_DMG;
    // The cartridge does not have the FM-1's final trim or routing stage.
    for (int i = 0; i < 4; i++) {
        song.gain[i] = 15;
        song.pan[i] = 3;
    }
    nb_reset(&player, &song);
    player.gain = 1;
    player.midi_out = 1; // local note hook, the worker has no device access
    nb_start(&player, &song, MODE_SONG, 0, 0, 0, 0);
    if (!player.playing)
        return -2;
    GB_random_seed(0x4e4942424c45ULL);
    srand(1);
    gb = GB_init(GB_alloc(), color ? GB_MODEL_CGB_E : GB_MODEL_DMG_B);
    GB_set_pixels_output(gb, lcd);
    GB_set_rgb_encode_callback(gb, color_pixel);
    GB_set_rendering_disabled(gb, true);
    GB_set_turbo_mode(gb, true, true);
    GB_set_sample_rate(gb, RATE);
    GB_set_highpass_filter_mode(gb, GB_HIGHPASS_ACCURATE);
    GB_apu_set_sample_callback(gb, sound);
    GB_set_write_memory_callback(gb, trace);
    startup(color);
    GB_load_rom_from_buffer(gb, rom, sizeof rom);
    if (GB_save_battery_size(gb) != sizeof save)
        return -3;
    memcpy(GB_get_direct_access(gb, GB_DIRECT_ACCESS_CART_RAM, NULL, NULL), save, sizeof save);
    want = frames;
    return 0;
}
static int advance_nibble(void) {
    int32_t block[256 * 2];
    int pos = (int)player.frames;
    nb_render(&player, &song, block, 256, 4096);
    if (!started[1])
        return pos > 12 * RATE || !player.playing ? -4 : 0;
    int i = origin > pos ? origin - pos : 0;
    for (; i < 256 && b < want; i++, b++) {
        stereo[1][2 * b] = (int16_t)nearbyintf(block[2 * i] / 256.f);
        stereo[1][2 * b + 1] = (int16_t)nearbyintf(block[2 * i + 1] / 256.f);
    }
    return 0;
}
// Each call completes a bounded number of video frames. Time in the
// UI thread does not change the emulated tick or hardware clock.
EXPOSE(step) int step(void) {
    if (!gb || !want)
        return -1;
    for (int i = 0; i < 12; i++) {
        if (passed == WARM) {
            const uint8_t *ram = GB_get_direct_access(gb, GB_DIRECT_ACCESS_CART_RAM, NULL, NULL);
            if (memcmp(ram, save, 0x3fc1) || memcmp(ram + 0x3fc2, save + 0x3fc2, 0x8000 - 0x3fc2))
                return -5;
            booted = 1;
            GB_set_key_mask(gb, GB_KEY_START_MASK);
        }
        if (passed == WARM + 5)
            GB_set_key_mask(gb, 0);
        if (a < want)
            GB_run_frame(gb);
        passed++;
        if (booted && b < want)
            for (int j = 0; j < 3 && b < want; j++)
                if (advance_nibble() < 0)
                    return -4;
        if (delay > 12 * RATE || passed > WARM + 2000)
            return -6;
        if (a == want && b == want) {
            clock_frames = passed - WARM;
            return 100;
        }
    }
    return !booted ? passed * 30 / WARM : 30 + 69 * nb_min(a, b) / want;
}
EXPOSE(detail) int detail(int n) {
    return n == 0 ? delay : n == 1 ? origin : n == 2 ? (int)writes : (int)clock_frames;
}
