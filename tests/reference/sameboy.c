// SPDX-License-Identifier: MPL-2.0
// Local measurement fixture. SameBoy 1.0.5 exposes internal APU timing
// when compiled with GB_INTERNAL. Only the observer below needs that state.
// Records stereo audio and bus writes to the Game Boy's 0xff10..0xff3f audio registers.
// The operator supplies the unmodified tracker and the open SameBoy replacement boot program.
#include <Core/gb.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static GB_gameboy_t *gb;
static uint32_t frame[160 * 144];
static uint8_t *checkpoint;
static size_t cp_size;
enum { FRAMES = 44100 * 40, EVENTS = 1 << 19 };
static GB_sample_t sound[FRAMES];
static uint32_t event[EVENTS][2];
static int samples, events;
enum { CLOCK_EVENTS = 4096 };
static uint32_t phase[CLOCK_EVENTS][9];
static int times, strikes;
// One low byte of the free-running 2 MHz divider resolves timing
// within a 44.1 kHz frame, even when more than one sample of APU
// work is pending. Per-channel arrays contain no audio or ROM bytes.
static int nr4_count[4];
// The first two PU1 register bursts. Clock phase modulo 512 DMG
// cycles complements the much coarser audio sample counter.
static uint8_t pu1_phase[10];
static int pu1_writes;
static int pu1_gap;
// Time to the next DIV-APU sweep clock in 2 MHz counts. Reading the
// emulator's counters does not cause a second bus transaction.
int gb_pulse_div(void) {
    return pu1_gap;
}
int gb_pu1_clocks(uint8_t *dst) {
    memcpy(dst, pu1_phase, pu1_writes);
    return pu1_writes;
}
static uint8_t nr4_edge[4][CLOCK_EVENTS];
int gb_nr4_times(int ch, uint8_t *out, int n) {
    if ((unsigned)ch > 3 || n < nr4_count[ch] || nr4_count[ch] == CLOCK_EVENTS)
        return -1;
    memcpy(out, nr4_edge[ch], nr4_count[ch]);
    return nr4_count[ch];
}
static uint32_t wave_offset[CLOCK_EVENTS];
int gb_wave_starts(uint32_t *out, int limit) {
    if (strikes > limit || strikes >= CLOCK_EVENTS)
        return -1;
    memcpy(out, wave_offset, strikes * sizeof *out);
    return strikes;
}
void *gb_clocks(void) {
    return phase;
}
int gb_times(void) {
    return times;
}

static uint32_t rgb(GB_gameboy_t *ctx, uint8_t r, uint8_t g, uint8_t b) {
    return (uint32_t)r | (uint32_t)g << 8 | (uint32_t)b << 16 | 0xff000000u;
}
static void audio(GB_gameboy_t *ctx, GB_sample_t *s) {
    if (samples < FRAMES)
        sound[samples++] = *s;
}
static bool bus(GB_gameboy_t *ctx, uint16_t addr, uint8_t b) {
    // Read the APU before the write. No emulated read transactions here,
    // as those could flush the lazy divider and change the signal.
    if (addr == 0xff14 && (b & 128) && !pu1_gap) {
        int ticks = 1 + ((2u - ctx->apu.div_divider) & 3);
        int shift = ctx->cgb_double_speed ? 2 : 1;
        pu1_gap = ticks * 4096 - ((ctx->div_counter >> shift) & 4095);
    }
    if (addr >= 0xff10 && addr <= 0xff14 && pu1_writes < 10)
        pu1_phase[pu1_writes++] = ctx->apu.noise_channel.alignment + ctx->apu.apu_cycles;
    if ((addr == 0xff22 || addr == 0xff23) && times < CLOCK_EVENTS) {
        uint32_t *out = phase[times++];
        out[0] = samples;
        out[1] = addr & 255;
        out[2] = b;
        out[3] = ctx->apu.noise_channel.alignment;
        out[4] = ctx->apu.apu_cycles;
        out[5] = ctx->apu.noise_channel.counter;
        out[6] = ctx->apu.noise_channel.counter_countdown;
        out[7] = ctx->apu.noise_channel.lfsr;
        out[8] = ctx->apu.noise_feedback_latch;
    }
    // SameBoy schedules band-limited transitions on its own audio
    // timeline. Add the 2 MHz clocks still pending at the bus write
    // to its Q28 fraction. Unlike the CPU sample counter this includes
    // the renderer phase after checkpoint loads. Units: Q22 frames.
    if ((addr == 0xff14 || addr == 0xff19 || addr == 0xff1e || addr == 0xff23) && (b & 128)) {
        int ch = (addr - 0xff14) / 5;
        if (nr4_count[ch] < CLOCK_EVENTS)
            nr4_edge[ch][nr4_count[ch]++] = ctx->apu.noise_channel.alignment + ctx->apu.apu_cycles;
    }
    if (addr == 0xff1e && (b & 128) && strikes < CLOCK_EVENTS)
        wave_offset[strikes++] = (ctx->apu_output.sample_fraction >> 6) + ctx->apu.apu_cycles * (2 * 44100u);
    if (addr >= 0xff10 && addr < 0xff40 && events < EVENTS) {
        event[events][0] = samples;
        event[events++][1] = ((addr & 255) << 8) | b;
    }
    return true;
}
void gb_end(void) {
    if (gb) {
        GB_free(gb);
        GB_dealloc(gb);
        gb = NULL;
    }
    free(checkpoint);
    checkpoint = NULL;
}
void gb_zero(void) {
    samples = events = times = strikes = 0;
    pu1_writes = pu1_gap = 0;
    memset(nr4_count, 0, sizeof nr4_count);
}
int gb_begin(const char *boot, const char *tracker, int cgb) {
    gb_end();
    // Keep power-on randomness repeatable across the solo and full-mix
    // passes, without changing the ROM or disabling the emulator's RNG.
    GB_random_seed(0x4e4942424c45ULL);
    srand(1);
    gb = GB_init(GB_alloc(), cgb ? GB_MODEL_CGB_E : GB_MODEL_DMG_B);
    GB_set_pixels_output(gb, frame);
    GB_set_rgb_encode_callback(gb, rgb);
    GB_set_turbo_mode(gb, true, true);
    GB_set_sample_rate(gb, 44100);
    GB_set_highpass_filter_mode(gb, GB_HIGHPASS_ACCURATE);
    GB_apu_set_sample_callback(gb, audio);
    GB_set_write_memory_callback(gb, bus);
    if (GB_load_boot_rom(gb, boot))
        return -1;
    if (GB_load_rom(gb, tracker))
        return -2;
    gb_zero();
    return GB_save_battery_size(gb);
}
void gb_run(int mask, int frames) {
    GB_set_key_mask(gb, mask);
    for (int i = 0; i < frames; i++)
        GB_run_frame(gb);
}
void gb_mark(void) {
    free(checkpoint);
    cp_size = GB_get_save_state_size(gb);
    checkpoint = malloc(cp_size);
    GB_save_state_to_buffer(gb, checkpoint);
}
int gb_restore(void) {
    gb_zero();
    return checkpoint ? GB_load_state_from_buffer(gb, checkpoint, cp_size) : -1;
}
void *gb_ram(void) {
    return GB_get_direct_access(gb, GB_DIRECT_ACCESS_CART_RAM, NULL, NULL);
}
void *gb_display(void) {
    return frame;
}
void *gb_audio(void) {
    return sound;
}
void *gb_events(void) {
    return event;
}
int gb_samples(void) {
    return samples;
}
int gb_writes(void) {
    return events;
}

// In a separate measurement pass, sample NR52 after each complete audio
// frame using the observer API. Never read an APU register inside a sound
// callback, since a read can itself synchronize the audio clock.
static uint8_t status[100000];
static uint8_t volumes[100000][4];
void *gb_levels(void) {
    return volumes;
}
static uint16_t pu1_period[100000];
void *gb_pu1_period(void) {
    return pu1_period;
}
void *gb_status(int count) {
    if (count < 1 || count > (int)sizeof status)
        return NULL;
    gb_zero();
    GB_set_key_mask(gb, 128);
    for (int i = 0; i < count; i++) {
        if (i == 3600)
            GB_set_key_mask(gb, 0);
        while (samples <= i)
            GB_run(gb);
        status[i] = GB_safe_read_memory(gb, 0xff26);
        for (int ch = 0; ch < 4; ch++)
            volumes[i][ch] = (status[i] & (1 << ch)) ? GB_get_channel_volume(gb, (GB_channel_t)ch) : 0;
        pu1_period[i] = (status[i] & 1) ? 2048 - GB_get_channel_period(gb, GB_SQUARE_1) : 0;
    }
    return status;
}

// Isolate an output without changing the tracker's schedule or the
// underlying sound generator. Compare the register logs across passes.
void gb_solo(int ch) {
    for (int i = 0; i < 4; i++)
        GB_set_channel_muted(gb, (GB_channel_t)i, ch >= 0 && ch != i);
}

// Isolated register probe. This CGB-E instance has no ROM, no running CPU,
// and never shares a checkpoint with a tracker measurement.
int gb_pin(int prev, int next, int counter, int state, int before7) {
    static GB_gameboy_t *probe;
    if (prev < 0) {
        if (probe) {
            GB_free(probe);
            GB_dealloc(probe);
            probe = NULL;
        }
        return 0;
    }
    if (!probe) {
        probe = GB_init(GB_alloc(), GB_MODEL_CGB_E);
        GB_write_memory(probe, 0xff00 + GB_IO_NR52, 128);
        GB_write_memory(probe, 0xff00 + GB_IO_NR42, 240);
        GB_write_memory(probe, 0xff00 + GB_IO_NR44, 128);
    }
    probe->io_registers[GB_IO_NR43] = prev;
    probe->apu.noise_channel.lfsr = state;
    probe->apu.noise_channel.counter = counter;
    probe->apu.noise_channel.narrow = (prev & 8) != 0;
    probe->apu.lfsr_stepped_in_narrow = probe->apu.noise_channel.narrow;
    probe->apu.lfsr_bit_7_before_step = before7;
    GB_write_memory(probe, 0xff00 + GB_IO_NR43, next);
    return probe->apu.noise_channel.lfsr;
}
