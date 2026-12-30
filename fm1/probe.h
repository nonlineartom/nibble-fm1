// SPDX-License-Identifier: MPL-2.0
// Host-only probes do not enter the device binary.
int app_expect(const char *what, int *got) {
    int f = nb_chosen_phrase();
    NbCell r = f < 255 ? songdata.phrase[f][ed.row] : (NbCell){0, 255, 0, 0};
    NbLane *v = player.v + ed.channel;
#define NB_EXPECT(key, x)                                                                                    \
    if (nb_string_eq(what, key)) {                                                                           \
        *got = (int)(x);                                                                                     \
        return 1;                                                                                            \
    }
    NB_EXPECT("page", ed.page)
    NB_EXPECT("check", check.running)
    NB_EXPECT("check_id", check.id)
    NB_EXPECT("check_color", check.color)
    NB_EXPECT("check_amp", check.amp)
    NB_EXPECT("check_all", check.all)
    NB_EXPECT("channel", ed.channel)
    NB_EXPECT("row", nb_row())
    NB_EXPECT("song", ed.song)
    NB_EXPECT("link", ed.link)
    NB_EXPECT("chain", nb_chosen_chain())
    NB_EXPECT("phrase", f)
    NB_EXPECT("table", ed.table)
    NB_EXPECT("groove", ed.groove)
    NB_EXPECT("wave", ed.wave)
    NB_EXPECT("sweep", nb_current_inst()->sweep)
    NB_EXPECT("nr10", nb_sweep_target(0, 0))
    NB_EXPECT("width", nb_width_target(0, 0))
    NB_EXPECT("noise_base", nb_noise_keys() ? ed.noise_base : -1)
    NB_EXPECT("noise_key", ed.last[NOI])
    NB_EXPECT("wave_pick", nb_wave_keys() ? nb_wave_index(nb_current_inst()) : -1)
    NB_EXPECT("wave_start", nb_current_inst()->frame)
    NB_EXPECT("wave_play", nb_current_inst()->play)
    NB_EXPECT("wave_ram", player.v[WAV].tone.ram_frame)
    NB_EXPECT("duty", nb_current_inst()->duty)
    NB_EXPECT("code", r.note)
    NB_EXPECT("note", r.note && r.note != NB_CUT
                          ? nb_sound_note(r.note, nb_type(&songdata, ed.channel,
                                                          r.ins == NB_NONE ? ed.brush[ed.channel] : r.ins))
                          : r.note)
    NB_EXPECT("instrument", r.ins)
    NB_EXPECT("brush", ed.brush[ed.channel])
    NB_EXPECT("command", r.fx)
    NB_EXPECT("value", r.arg)
    NB_EXPECT("volume", songdata.gain[ed.channel])
    NB_EXPECT("dirty", ed.dirty)
    NB_EXPECT("play", player.playing)
    NB_EXPECT("armed", ed.armed)
    NB_EXPECT("key", v->note)
    NB_EXPECT("active", v->active)
    NB_EXPECT("tick", player.ticks)
    NB_EXPECT("mode", player.mode)
    NB_EXPECT("bpm", player.bpm)
    NB_EXPECT("timer", songdata.timing)
    NB_EXPECT("amp", songdata.amp)
    NB_EXPECT("safe", nb_current_inst()->safe)
    NB_EXPECT("nr43", player.v[NOI].tone.noise_live)
    NB_EXPECT("octave", prefs.octave)
    NB_EXPECT("mask", player.mute)
    NB_EXPECT("solo", player.solo)
    NB_EXPECT("slot", prefs.slot)
    NB_EXPECT("count", history.count)
    NB_EXPECT("undo", history.cursor)
    NB_EXPECT("range", ed.range)
    NB_EXPECT("file", ed.file)
    NB_EXPECT("sync", prefs.sync)
    NB_EXPECT("cell", nb_packed(songdata.wave[ed.wave], ed.pos[PG_WAVE]))
    NB_EXPECT("gtime", songdata.grooves[ed.groove][ed.pos[PG_GROOVE]])
    NB_EXPECT("itbl", nb_current_inst()->table)
    NB_EXPECT("kit", ed.kit_ok)
    NB_EXPECT("multitrack", prefs.multitrack)
    NB_EXPECT("pre", prefs.stem_pre)
    NB_EXPECT("trim", prefs.stem_trim)
    NB_EXPECT("midi_track", prefs.midi_track)
    NB_EXPECT("send", prefs.thru)
    NB_EXPECT("queued", v->queued)
    NB_EXPECT("fast_queue", v->fast_queue)
    NB_EXPECT("running", v->running)
    NB_EXPECT("at", v->song)
    NB_EXPECT("lane_row", v->row)
    NB_EXPECT("wheel", v->wheel)
    NB_EXPECT("monitor_duty", v->voice.duty)
    NB_EXPECT("monitor_inst", v->inst)
    NB_EXPECT("ins", ed.ins)
#undef NB_EXPECT
    return 0;
}

#if defined(PLAT_WEB) && defined(FM1B_EMU_DATA)
// The offline panel runs the host build in an AudioWorklet. Only expose copies
// of state and the validated project paths. The board never sees these symbols.
#pragma push_macro("__attribute__")
#undef __attribute__
#define NB_EXPORT __attribute__((used, visibility("default")))
static int kit_generation;
NB_EXPORT int *nb_web_view(void) {
    static int state[57 + 16 + 4];
    int before = -1, source = -1;
    int width = nb_width_target(&before, &source);
    int from = -1, patch = -1;
    int sweep = nb_sweep_target(&from, &patch);
    int editing = ed.channel == PU1 && ed.page == PG_INST && nb_parameter(PG_INST, nb_row(), 3) == PAR_SWEEP
                      ? (nb_current_inst()->sweep ^ 127)
                      : -1;
    int values[] = {ed.page,
                    nb_row(),
                    ed.channel,
                    ed.song,
                    ed.link,
                    nb_chosen_phrase(),
                    ed.ins,
                    ed.armed,
                    ed.page == PG_CHECK ? check.running : player.playing,
                    player.mode,
                    player.bpm,
                    player.mute,
                    player.solo,
                    prefs.step,
                    prefs.octave,
                    prefs.slot,
                    ed.dirty,
                    ed.generation,
                    ed.knob,
                    ed.bank,
                    ed.table,
                    ed.groove,
                    ed.wave,
                    ed.word,
                    ed.file,
                    ed.slot,
                    ed.range,
                    ed.range_end,
                    history.cursor,
                    history.count,
                    ed.kit_ok,
                    kit_generation,
                    prefs.sync,
                    ed.buttons,
                    (int)mid_keys,
                    ed.keys,
                    prefs.color,
                    ed.file_dirty,
                    ed.pos[PG_HELP],
                    ed.confirm,
                    nb_chosen_chain(),
                    prefs.multitrack,
                    prefs.stem_pre,
                    prefs.stem_trim,
                    ed.page == PG_PHRASE ? nb_frame_target(0) : -1,
                    sweep,
                    from,
                    patch,
                    editing,
                    width,
                    before,
                    source,
                    nb_pulse_keys() ? nb_current_inst()->duty : -1,
                    nb_noise_keys() ? ed.noise_base : -1,
                    ed.last[NOI],
                    player.v[NOI].active ? player.v[NOI].tone.noise_live : -1,
                    nb_noise_keys() ? nb_current_inst()->safe : -1};
    _Static_assert(sizeof state == sizeof values + 20 * sizeof(int), "panel state size");
    nb_copy(state, values, sizeof values);
    // Reuse the device's tracker labels and register mapping on the web keys.
    for (int i = 0; i < 16; i++) {
        uint32_t code = 0;
        if (nb_noise_keys()) {
            char text[4] = {0};
            int note = nb_pair_note(i);
            nb_note_label(text, note, NOISE);
            code = (uint32_t)nb_noise_shape(note) << 24 | text[0] | (text[1] << 8) | (text[2] << 16);
        }
        state[57 + i] = (int)code;
    }
    state[73] = nb_wave_keys() ? nb_current_inst()->play : -1;
    state[74] = nb_wave_keys() ? nb_current_inst()->frame : -1;
    state[75] = ed.wave_pitch;
    state[76] = nb_wave_keys() && player.v[WAV].active && player.v[WAV].type == WAVE &&
                        player.v[WAV].inst == ed.ins
                    ? player.v[WAV].tone.ram_frame : -1;
    return state;
}
NB_EXPORT const char *nb_web_description(void) {
    static NbLine line;
    line.used = 0;
    line.text[0] = 0;
    read_description(&line, -1);
    return line.text;
}
NB_EXPORT const char *nb_web_title(void) {
    return songdata.title;
}
NB_EXPORT const char *nb_web_caption(int which) {
    if (which == 4)
        return pg_names[ed.page];
    if (which == 5)
        return ed.toast_end ? ed.message : "";
    if (which == 6)
        return ed.ins == NB_SPEECH ? "VOICE" : nb_current_inst()->name;
    if (which < 0 || which > 3)
        return "";
    int pg = ed.page, row = nb_row(), k = which;
    if (pg == PG_CHECK)
        return ((const char *[]){"TEST", "CHIP", "AMP", "PLAY"})[k];
    if (pg == PG_INST || pg == PG_SYNTH || pg == PG_PROJECT || pg == PG_FILES)
        return nb_param_name[nb_parameter(pg, row, k)];
    if (pg == PG_MIX && k == 3 && (ed.buttons & NB_BIT(B_SEL)))
        return "AMP";
    if (pg == PG_SONG || pg == PG_MIX || pg == PG_LIVE)
        return chan_names[k];
    if (pg == PG_PHRASE)
        return ((const char *[]){"NOTE", "INST", "CMD", "VALUE"})[k];
    if (pg == PG_CHAIN)
        return ((const char *[]){"PHRASE", "TRANS", "CHAIN", "BPM"})[k];
    if (pg == PG_TABLE)
        return ((const char *[]){"ENV", "TRANS", ed.bank ? "CMD B" : "CMD A", "VALUE"})[k];
    if (pg == PG_WAVE)
        return ((const char *[]){"LEVEL", "WAVE", "GAIN", "ROTATE"})[k];
    if (pg == PG_GROOVE)
        return ((const char *[]){"TICKS", "SWING", "GROOVE", "BPM"})[k];
    if (pg == PG_WORD)
        return ((const char *[]){"PHONE", "HOLD", "CHAR", "NAME"})[k];
    return "PAGE";
}
NB_EXPORT uint32_t nb_web_size(void) {
    return sizeof songdata;
}
NB_EXPORT uint32_t nb_web_kit_size(void) {
    return sizeof userkit;
}
NB_EXPORT uint8_t *nb_web_scratch(void) {
    return incoming.bytes;
}
NB_EXPORT NbProject *nb_web_export(void) {
    nb_seal(&songdata, sizeof songdata);
    return &songdata;
}
NB_EXPORT NbProject *nb_web_template(int example) {
    nb_init(&incoming.song, example);
    return &incoming.song;
}
NB_EXPORT NbProject *nb_web_slot(int slot) {
    if (slot < 0 || slot >= NB_SLOTS || !nb_read(slot, &incoming.song) || !nb_valid(&incoming.song))
        return 0;
    return &incoming.song;
}
NB_EXPORT NbKit *nb_web_kit(void) {
    return ed.kit_ok ? &userkit : 0;
}
NB_EXPORT int nb_web_open(uint32_t n) {
    if (n != sizeof songdata || !nb_valid(&incoming.song))
        return 0;
    app_panic();
    songdata = incoming.song;
    prefs.slot = NB_NONE;
    nb_enter_project(-1);
    ed.dirty = 1;
    history.saved = -1;
    nb_notice("PROJECT OPEN", "SAVE TO SLOT");
    return 1;
}
NB_EXPORT int nb_web_install_kit(uint32_t n) {
    if (n != sizeof userkit || !nb_kit_valid(&incoming.kit))
        return 0;
    if (app_file_begin(NB_SLOTS, n))
        return -1;
    // The bytes are already in the same staging area used by the device.
    ed.transfer_pos = (int)n;
    if (app_file_commit(NB_SLOTS, n, nb_crc(incoming.bytes, n)))
        return 0;
    kit_generation++;
    nb_notice("USER KIT", "WAV 0B");
    return 1;
}
// Offline export starts on a new, isolated instance. No UI timers, MIDI, or
// live playback position from the musician's running instance are touched.
NB_EXPORT int nb_web_bounce(int mask, int row) {
    if (row < 0 || row > 255)
        return 0;
    player.sync = CLOCK_INT;
    player.midi_out = 0;
    player.mute = mask & 15;
    player.solo = -1;
    player.gain = 1.0f;
    nb_start(&player, &songdata, MODE_SONG, 0, row, 0, 0);
    return player.playing;
}
// Six-channel WAV export. The external USB return is deliberately absent.
NB_EXPORT int16_t *nb_web_six(int frames, int pre, int trim) {
    static int32_t mix[2048];
    static int16_t split[4096], output[6144];
    if (frames < 1 || frames > 1024)
        return 0;
    player.stem_pre = pre != 0;
    player.stem_trim = nb_limit(trim, 0, 2);
    nb_render_stems(&player, &songdata, mix, (uint32_t)frames, 4096, split);
    for (int i = 0; i < frames; i++) {
        for (int j = 0; j < 2; j++)
            output[i * 6 + j] = (int16_t)nb_limit((mix[2 * i + j] + 128) >> 8, -32768, 32767);
        for (int j = 0; j < 4; j++)
            output[i * 6 + 2 + j] = split[4 * i + j];
    }
    return output;
}
NB_EXPORT void nb_web_input(void) {
    nb_inputs();
}
NB_EXPORT void nb_web_panic(void) {
    app_panic();
    ed.armed = 0;
    ed.need = 1;
}
#undef NB_EXPORT
#pragma pop_macro("__attribute__")
#endif
