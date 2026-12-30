// SPDX-License-Identifier: MPL-2.0
// Link the whole editor with the board project's simulated flash, USB files,
// MIDI and display. The firmware itself does not contain this main program.
#define main fm1_base_main
#include "plat_host.c"
#undef main
#include <assert.h>

static NbProject older, newer, received;
static NbKit bank;
static void send_file(int slot, const void *ptr, int len) {
    const uint8_t *data = ptr;
    assert(app_file_begin(slot, len) == 0);
    assert(app_file_write(slot, 1, data, 9) != 0);
    assert(app_file_write(slot, 0, data, (uint32_t)-1) != 0);
    for (int i = 0; i < len; i += 193) {
        int n = nb_min(193, len - i);
        assert(app_file_write(slot, i, data + i, n) == 0);
    }
}
static void recovery(void) {
    boot();
    nb_save(0);
    older = songdata;
    songdata.tempo = 139;
    nb_changed();
    nb_save(0);
    assert(!ed.dirty && prefs.slot == 0);
    newer = songdata;
    boot();
    assert(!memcmp(&songdata, &newer, sizeof newer));
    const plat_file_t *pair = &nb_files[0];
    assert(plat_file_data(pair) == plat_data(pair->b + PLAT_FILE_HEAD));
    // Simulate a torn write of the commit header.
    uint8_t *header = (uint8_t *)plat_data(pair->b);
    uint8_t original = header[2];
    header[2] = 0xff;
    boot();
    assert(!memcmp(&songdata, &older, sizeof older));
    header[2] = original;
    // The header is fine, but one saved data bit has flipped.
    ((uint8_t *)plat_file_data(pair))[209] ^= 1;
    boot();
    assert(!memcmp(&songdata, &older, sizeof older));
    assert(app_file_read(0, 0, (uint8_t *)&received, sizeof received) == 0);
    assert(!memcmp(&received, &older, sizeof older));
    // Abort repair after writing an incomplete new payload.
    plat_file_t target;
    assert(nb_source(0, &target, 1) == 2);
    assert(!plat_file_begin(&target, sizeof newer));
    assert(!plat_file_write(&target, 0, &newer, 512));
    boot();
    assert(!memcmp(&songdata, &older, sizeof older));
    songdata = newer;
    nb_save(0);
    assert(nb_read(0, &received) == 1);
    assert(!memcmp(&received, &newer, sizeof newer));
    // Damage the opposite bank and actually finish the repair this time.
    songdata = older;
    nb_save(0);
    assert(plat_file_data(pair) == plat_data(pair->a + PLAT_FILE_HEAD));
    ((uint8_t *)plat_file_data(pair))[26] ^= 1;
    boot();
    assert(!memcmp(&songdata, &newer, sizeof newer));
    songdata = older;
    nb_save(0);
    boot();
    assert(!memcmp(&songdata, &older, sizeof older));
    puts("A/B storage passed including header damage, CRC failure and interrupted repair.");
}
static void companion(void) {
    unsigned n = sizeof newer;
    uint32_t crc = nb_crc(&newer, n);
    assert(app_file_begin(1, n - 1));
    assert(app_file_begin(5, n));
    assert(!app_file_begin(1, n));
    assert(!app_file_write(1, 0, (uint8_t *)&newer, 101));
    assert(app_file_commit(1, n, crc));
    assert(plat_file_size(nb_files + 1) < 0);
    send_file(1, &newer, n);
    assert(app_file_commit(1, n, crc ^ 1));
    assert(plat_file_size(nb_files + 1) < 0);
    received = newer;
    received.inst[4].type = 254;
    nb_seal(&received, n);
    send_file(1, &received, n);
    assert(app_file_commit(1, n, nb_crc(&received, n)));
    send_file(1, &newer, n);
    ed.file = FILE_LOAD;
    ed.slot = 0;
    nb_file_action();
    assert(app_file_commit(1, n, crc));
    assert(plat_file_size(nb_files + 1) < 0);
    assert(!memcmp(&songdata, &older, sizeof older));
    for (int i = 1; i < 4; i++) {
        send_file(i, &newer, n);
        assert(app_file_commit(i, n, crc) == 0);
        assert(!memcmp(&songdata, &older, sizeof older));
        assert(nb_read(i, &received) == 1);
        assert(!memcmp(&newer, &received, n));
    }
    nb_start(&player, &songdata, MODE_SONG, 0, 0, 0, 0);
    assert(app_file_begin(0, n));
    app_panic();
    // Previous bank capacity. Verify cold migration without rewriting
    // the only existing copy, including an invalid CRC.
    const plat_file_t old = {0xd7000u, 0xda000u, 0x3000u};
    unsigned oldsize = 12098;
    memcpy(bank.magic, "NBK1", 4);
    memset(bank.data, 0xad, 12000);
    nb_seal(&bank, oldsize);
    assert(plat_file_begin(&old, oldsize) == 0);
    for (unsigned off = 0; off < oldsize; off += 256) {
        unsigned n = nb_min(oldsize - off, 256);
        assert(!plat_file_write(&old, off, (uint8_t *)&bank + off, n));
    }
    assert(!plat_file_commit(&old, oldsize, nb_crc(&bank, oldsize)));
    boot();
    assert(ed.kit_ok && nb_kit_valid(&userkit));
    assert(userkit.data[11999] == 0xad && userkit.data[12000] == 0x88);
    assert(plat_file_size(nb_files + 4) < 0);
    ((uint8_t *)plat_file_data(&old))[548] ^= 4;
    boot();
    assert(!ed.kit_ok);
    ((uint8_t *)plat_file_data(&old))[548] ^= 4;
    memcpy(bank.magic, "NBK2", 4);
    memset(bank.name, 'X', sizeof bank.name);
    for (int i = 0; i < 15; i++)
        bank.ends[i][0] = i + 1;
    memset(bank.data, 0x78, sizeof bank.data);
    bank.ends[14][0] = (NB_KIT_BYTES * 2) & 255;
    bank.ends[14][1] = (NB_KIT_BYTES * 2) >> 8;
    bank.data[NB_KIT_BYTES - 1] = 0x05;
    for (int i = 0; i < KIT_WINDOWS; i++)
        memcpy((uint8_t *)&bank + KIT_FIRST_GAP + 4088 * i, "123456AT", 8);
    nb_seal(&bank, sizeof bank);
    send_file(4, &bank, sizeof bank);
    assert(!app_file_commit(4, sizeof bank, nb_crc(&bank, sizeof bank)));
    assert(ed.kit_ok && player.user == &userkit);
    boot();
    assert(ed.kit_ok && !memcmp(&userkit, &bank, sizeof bank));
    const plat_file_t *kitpair = nb_files + 4;
    for (int pass = 0; pass < 2; pass++) {
        const uint8_t *raw = plat_file_data(kitpair);
        assert(raw && plat_file_size(kitpair) == KIT_PHYSICAL);
        for (int gap = 0; gap < KIT_WINDOWS; gap++)
            for (int j = 0; j < 8; j++)
                assert(raw[KIT_FIRST_GAP + 4096 * gap + j] == 255);
        NbKit got;
        assert(app_file_read(4, sizeof got, (uint8_t *)&got, 1));
        for (unsigned off = 0; off < sizeof got; off += 189)
            assert(!app_file_read(4, off, (uint8_t *)&got + off, nb_min(sizeof got - off, 189)));
        assert(!memcmp(&got, &bank, sizeof got));
        if (pass == 0) {
            bank.data[0] = 0x56;
            nb_seal(&bank, sizeof bank);
            send_file(4, &bank, sizeof bank);
            assert(!app_file_commit(4, sizeof bank, nb_crc(&bank, sizeof bank)));
            assert(raw != plat_file_data(kitpair));
        }
    }
    ((uint8_t *)plat_file_data(kitpair))[KIT_FIRST_GAP] = 0;
    boot();
    assert(ed.kit_ok && userkit.data[0] == 0x78);
    assert(nb_kit_valid(&userkit) && userkit.data[NB_KIT_BYTES - 1] == 0x05);
    puts("Kit banks passed selection, old-file conversion, guarded pages, readback and recovery.");
    send_file(0, &newer, n);
    assert(!app_file_commit(0, n, crc));
    assert(!memcmp(&songdata, &older, sizeof older) && ed.dirty && prefs.slot == NB_NONE);
    boot();
    assert(!memcmp(&songdata, &newer, n));
    puts("Streamed projects A-D and sample bank. Rejected short, busy, bad CRC, invalid and superseded "
         "writes.");
}

static void down_key(int key, int velocity) {
    ed.keys |= NB_BIT(key);
    nb_key_press(key, velocity);
}
static void lift_key(int key) {
    ed.keys &= ~NB_BIT(key);
    nb_key_release(key);
}
static void voices(void) {
    boot();
    nb_init(&songdata, 0);
    nb_enter_project(-1);
    prefs.octave = 0;
    prefs.velocity = 1;
    prefs.listen = 1;
    ed.channel = PU1;
    NbLane *a = player.v + PU1, *b = player.v + PU2;
    down_key(7, 94);
    down_key(11, 104);
    down_key(14, 85);
    assert(a->note == 67 && a->live_key == 14 && ed.held_count == 3);
    lift_key(11);
    assert(a->note == 67 && ed.held_count == 2);
    ed.channel = PU2;
    down_key(2, 80);
    assert(b->live_key == 2 && b->note == 55);
    lift_key(14);
    assert(a->note == 60 && a->live_key == 7 && a->velocity == 94);
    assert(b->live_key == 2 && b->note == 55);
    lift_key(2);
    assert(b->live_key == -1 && a->live_key == 7);
    // Two different physical keys at the same transposed pitch.
    ed.channel = PU1;
    prefs.octave = -1;
    down_key(19, 114);
    assert(a->note == 60 && a->live_key == 19 && a->velocity == 114);
    lift_key(7);
    assert(a->live_key == 19 && a->velocity == 114);
    ed.channel = PU2;
    prefs.octave = 0;
    down_key(7, 82);
    assert(a->note == b->note && b->live_key == 7);
    lift_key(19);
    assert(a->live_key == -1 && b->live_key == 7);
    lift_key(7);
    assert(b->live_key == -1 && ed.held_count == 0);
    // Do not re-trigger an already lifted key on the same input scan.
    down_key(5, 90);
    down_key(9, 90);
    ed.keys = 0;
    nb_key_release(9);
    assert(b->live_key == -1);
    nb_key_release(5);
    assert(ed.held_count == 0);
    // MIDI takes over this lane, with an independent note identifier.
    down_key(2, 90);
    down_key(5, 88);
    nb_play_key(PU2, 64, 75, 192);
    lift_key(5);
    lift_key(2);
    assert(b->live_key == 192 && !ed.held_count);
    nb_key_off(&player, 192);
    // The pressure and note stack cannot restart a stopped instrument.
    down_key(2, 90);
    down_key(8, 102);
    app_panic();
    lift_key(8);
    lift_key(2);
    assert(!ed.held_count && !b->active);
    // Every physical key can be held, including the low and high ends.
    for (int j = 0; j < 27; ++j)
        down_key(j, 71 + j);
    assert(ed.held_count == 27);
    for (int j = 26; j >= 0; --j) {
        assert(b->live_key == j && b->velocity == 71 + j);
        lift_key(j);
    }
    assert(!ed.held_count && b->live_key == -1);
    // Entry mode never adds a note when another key is released.
    ed.channel = PU1;
    ed.armed = 1;
    prefs.step = 1;
    down_key(7, 96);
    down_key(10, 97);
    lift_key(10);
    assert(!ed.held_count && a->live_key == -1 && ed.row == 2);
    lift_key(7);
    ed.armed = 0;
    // Noise and one-shot sounds are not played a second time.
    ed.channel = NOI;
    down_key(1, 80);
    down_key(2, 80);
    lift_key(2);
    assert(player.v[NOI].live_key == -1 && !ed.held_count);
    lift_key(1);
    app_panic();
    boot();
    puts("Verified held keys, overlapping tracks, recording and per-key release.");
}

static uint32_t seed = 0xFEED45;
static int next_value(int n) {
    seed = seed * 1664525u + 1013904223u;
    return (int)((seed >> 8) % (unsigned)n);
}
static void calibration(void) {
    app_panic();
    older = songdata;
    bank = userkit;
    NbPrefs prior = prefs;
    int head = history.cursor, dirty = ed.dirty;
    ed.armed = 1;
    int mute = player.mute = 11, solo = player.solo = 3;
    nb_page(PG_CHECK);
    assert(ed.page == PG_CHECK);
    for (int i = 0; i < 16; i++) {
        int key = whitekeys[i];
        down_key(key, 80);
        lift_key(key);
        assert(check.running && check.color == (i >> 3));
        assert(check.id == ((i & 7) == 7 ? 0 : (i & 7)));
        assert(app_file_busy());
        int32_t buf[2 * 129];
        for (int j = 1; j <= 129; j++)
            app_render(buf, j, 4096);
        assert(check_synth.v[readings[check.id].channel].active);
        nb_key_press(blackkeys[2], 90);
        assert(!check.running);
        app_render(buf, 129, 4096);
        for (int j = 0; j < 258; j++)
            assert(!buf[j]);
    }
    for (int i = 0; i < 120; i++)
        nb_turn(EN_K1 + i % 4, (i & 4) ? 1 : -1);
    nb_page(PG_PHRASE);
    assert(!check.running && ed.armed && ed.dirty == dirty && history.cursor == head);
    assert(!memcmp(&songdata, &older, sizeof older) && !memcmp(&userkit, &bank, sizeof bank));
    assert(!memcmp(&prefs, &prior, sizeof prior));
    assert(player.mute == mute && player.solo == solo);
    player.mute = ed.armed = 0;
    player.solo = -1;
    puts("Chip Check kept the song, kit, record arm, preferences and mixer intact on all 16 keys.");
}

static void sweep_shortcut(void) {
    app_panic();
    nb_init(&songdata, 0);
    nb_enter_project(-1);
    ed.channel = PU1;
    nb_ensure(&songdata, 0, PU1, 0, 1);
    nb_page(PG_PHRASE);
    NbCell *phrase = songdata.phrase[0];
    songdata.inst[7] = songdata.inst[0];
    phrase[0] = (NbCell){13, 7, FX_S, 0};
    phrase[1] = (NbCell){0, NB_NONE, FX_S, 0x10};
    ed.row = 0;
    int from, patch;
    for (int initial = 0; initial < 128; ++initial) {
        songdata.inst[7].sweep = initial ^ 127;
        for (int arg = 0; arg < 256; ++arg) {
            phrase[0].arg = arg;
            int expect = ((initial - (arg & 240)) & 112) | ((initial - arg) & 15);
            assert(nb_sweep_target(&from, &patch) == expect && from == initial && patch == 7);
            assert(nb_adjust_arg(FX_S, arg, 1, 0) == ((arg & 240) | ((arg + 1) & 15)));
            assert(nb_adjust_arg(FX_S, arg, -1, 1) == ((arg - 16) & 255));
        }
    }
    songdata.inst[7].sweep = 0x3c ^ 127;
    phrase[0].arg = 0x21;
    assert(nb_sweep_target(&from, 0) == 0x1b && from == 0x3c);
    ed.row = 1;
    assert(nb_sweep_target(&from, &patch) == 0x0b && from == 0x1b && patch == 7);
    nb_button_press(B_FX, 0);
    assert(ed.page == PG_INST && ed.ins == 7 && ed.pos[PG_INST] == 1 && ed.knob == 3);
    nb_button_press(B_EDIT, 0);
    assert(ed.page == PG_PHRASE && ed.row == 1);
    phrase[1].ins = 0;
    assert(nb_sweep_target(&from, &patch) == 0x70 && from == 0 && patch == 0);
    phrase[1].ins = NB_NONE;
    ed.armed = 1;
    assert(nb_sweep_target(0, 0) == -1);
    ed.armed = 0;
    songdata.inst[7].table = 3;
    assert(nb_sweep_target(0, 0) == -1);
    songdata.inst[7].table = NB_NONE;
    phrase[0].fx = FX_H;
    assert(nb_sweep_target(0, 0) == -1);
    nb_button_press(B_FX, 0);
    assert(ed.page == PG_SYNTH);
    puts("Each S value and initial sweep, held and ambiguous targets and FX shortcut passed.");
}
static void frame_shortcut(void) {
    app_panic();
    nb_init(&songdata, 0);
    nb_enter_project(-1);
    ed.channel = WAV;
    nb_ensure(&songdata, 0, WAV, 0, 1);
    nb_page(PG_PHRASE);
    NbCell *phrase = songdata.phrase[0];
    phrase[0] = (NbCell){46, 2, 0, 0};
    phrase[2] = (NbCell){0, NB_NONE, FX_F, 1};
    phrase[3] = (NbCell){0, NB_NONE, FX_F, 255};
    ed.knob = 3;
    ed.row = 2;
    int from;
    for (int first = 0; first < 256; first++) {
        songdata.inst[2].frame = first;
        for (int d = 0; d < 256; ++d) {
            phrase[2].arg = d;
            assert(nb_frame_target(&from) == ((first + d) & 255) && from == first);
        }
    }
    songdata.inst[2].frame = 0;
    phrase[2].arg = 1;
    NbLine desc = {0};
    read_description(&desc, EN_K1 + 3);
    assert(strstr(desc.text, "F01") && strstr(desc.text, "EDIT WAVE 01"));
    nb_button_press(B_FX, 0);
    assert(ed.page == PG_WAVE && ed.wave == 1);
    nb_button_press(B_EDIT, 0);
    assert(ed.page == PG_PHRASE && ed.row == 2);
    ed.knob = 3;
    ed.row = 3;
    assert(nb_frame_target(&from) == 0 && from == 1);
    phrase[1] = (NbCell){0, 7, 0, 0};
    songdata.inst[7] = songdata.inst[2];
    songdata.inst[7].frame = 78;
    assert(nb_frame_target(&from) == 78 && from == 79);
    phrase[1].fx = FX_Z;
    assert(nb_frame_target(0) == -1);
    phrase[1].fx = FX_H;
    assert(nb_frame_target(0) == -1);
    phrase[1].fx = FX_NONE;
    songdata.inst[2].table = 3;
    assert(nb_frame_target(0) == -1);
    songdata.inst[2].table = NB_NONE;
    songdata.inst[2].play = LOOP;
    assert(nb_frame_target(0) == -1);
    nb_button_press(B_FX, 0);
    assert(ed.page == PG_SYNTH);
}
static void wave_drawing(void) {
    app_panic();
    nb_init(&songdata, 0);
    nb_enter_project(-1);
    ed.channel = WAV;
    nb_page(PG_WAVE);
    ed.wave = 3;
    prefs.step = 1;
    uint8_t *wave = songdata.wave[3];
    uint8_t shape[16];
    for (int i = 0; i < 32; i++)
        nb_pack(shape, i, (i * 5 + 1) & 15);
    ed.buttons = NB_BIT(B_SEQ);
    for (int begin = 0; begin < 32; begin++) {
        for (int end = 0; end < 32; end++) {
            for (int level = 0; level < 16; level++) {
                nb_copy(wave, shape, 16);
                nb_unmark();
                nb_select_at(begin);
                nb_select_at(end);
                int length = abs(end - begin);
                nb_draw_level(level);
                for (int i = 0; i < 32; i++) {
                    int expected = nb_packed(shape, i);
                    if (i == end)
                        expected = level;
                    else if (abs(i - begin) + abs(i - end) == length) {
                        int origin = nb_packed(shape, begin);
                        expected =
                            (int)(0.5 + origin + (double)(level - origin) * (i - begin) / (end - begin));
                    }
                    assert(nb_packed(wave, i) == expected);
                }
                assert(nb_row() == (length ? end : (end + 1) % 32));
            }
        }
    }
    nb_copy(wave, shape, 16);
    songdata.edited[0] = 1;
    ed.action = ed.dirty = 0;
    nb_baseline();
    for (int stride = 0; stride <= 16; stride++) {
        prefs.step = stride;
        for (int i = 0; i < 32; i++) {
            nb_unmark();
            nb_select_at(i);
            nb_draw_level(nb_packed(shape, i));
            assert(nb_row() == ((i + stride) & 31) && !ed.action);
        }
    }
    prefs.step = 0;
    nb_unmark();
    nb_select_row(0);
    songdata.tempo = 139;
    nb_changed();
    nb_remember();
    assert(history.cursor == 1);
    nb_button_press(B_SEQ, 0);
    nb_draw_level(8);
    nb_remember();
    assert(history.cursor == 2);
    nb_draw_level(1);
    nb_remember();
    assert(history.cursor == 1);
    nb_draw_level(14);
    nb_remember();
    assert(history.cursor == 2);
    nb_history_move(0);
    assert(songdata.tempo == 139 && !memcmp(wave, shape, 16));
    nb_history_move(1);
    assert(nb_packed(wave, 0) == 14);
    // Starting the next stroke within 420 ms must still make a new undo point.
    nb_button_press(B_SEQ, 0);
    nb_draw_level(11);
    nb_remember();
    assert(history.cursor == 3);
    nb_history_move(0);
    assert(nb_packed(wave, 0) == 14);
    nb_history_move(0);
    assert(!memcmp(wave, shape, 16));
    nb_unmark();
    nb_select_at(31);
    nb_select_at(0);
    nb_copy_range();
    assert(ed.clip_n == 32);
    ed.wave = 4;
    nb_paste();
    assert(!memcmp(songdata.wave[4], shape, 16));
    ed.buttons = 0;
    puts("Wave pad entry, undo, all 16384 endpoint/level combinations, strides and full waveform copy "
         "passed.");
}
static void exercise(int n) {
    for (int i = 0; i < n; i++) {
        int op = next_value(12), k = next_value(27), b = next_value(NB);
        int alt = next_value(5) == 0;
        ed.buttons = alt ? NB_BIT(B_SEL) : 0;
        if (alt)
            nb_button_press(B_SEL, 0);
        if (op < 6) {
            int d = (next_value(5) ? 1 : 1 + next_value(511)) * (next_value(2) ? 1 : -1);
            nb_turn(next_value(NE), d);
        } else if (op < 8) {
            if (op == 6 && !alt)
                ed.buttons = NB_BIT(B_SEQ);
            ed.keys = NB_BIT(k);
            nb_key_press(k, next_value(127) + 1);
            ed.keys = 0;
            nb_key_release(k);
        } else if (op == 8)
            nb_page(next_value(PG_COUNT));
        else if (b != B_SAVE && b != B_SEL && b != B_SEQ)
            nb_button_press(b, alt);
        ed.buttons = 0;
        ed.anchor = -1;
        nb_remember();
        // Exercise every text field through the production formatter, even
        // with no external reader connected. Never alter the user's data.
        NbLine line = {0};
        read_description(&line, (i % (NE + 1)) - 1);
        assert(line.used > 0 && line.used <= READ_MAX && !line.text[line.used]);
        for (int k = 0; k < line.used; k++)
            assert(line.text[k] >= 32 && line.text[k] <= 126);
        if (!(i % 40)) {
            nb_seal(&songdata, sizeof songdata);
            if (!nb_valid(&songdata)) {
                fprintf(stderr, "invalid project at %d page %d row %d seed %u\n", i, ed.page, nb_row(), seed);
                abort();
            }
            nb_force();
            nb_display();
        }
        int32_t audio[256];
        app_render(audio, 128, 4000);
    }
    printf("%d mixed editor events passed under address and undefined behaviour sanitizers.\n", n);
}
int main(int argc, char **argv) {
    plat_host_dir = "build";
    recovery();
    companion();
    voices();
    calibration();
    if (argc > 2)
        seed = (uint32_t)strtoul(argv[2], NULL, 0);
    exercise(argc > 1 ? atoi(argv[1]) : 16000);
    frame_shortcut();
    sweep_shortcut();
    wave_drawing();
    return 0;
}
