// SPDX-License-Identifier: MPL-2.0
static int nb_white(int key) {
    for (int i = 0; i < 16; i++)
        if (whitekeys[i] == key)
            return i;
    return -1;
}
static int nb_black(int key) {
    for (int i = 0; i < 11; i++)
        if (blackkeys[i] == key)
            return i;
    return -1;
}
static void nb_launch(int row, int ch) {
    uint32_t f = plat_lock();
    if (ch >= 0)
        nb_queue(&player, &songdata, ch, row);
    else if (!player.playing) {
        nb_start(&player, &songdata, MODE_SONG, ed.channel, row, 0, 0);
        player.mode = MODE_LIVE;
        for (int c = 0; c < 4; c++)
            if (songdata.song[row][c] == 255) {
                player.v[c].running = 0;
                player.v[c].active = 0;
            }
    } else
        for (int c = 0; c < 4; c++)
            nb_queue(&player, &songdata, c, row);
    plat_unlock(f);
    ed.need = 1;
}
static void nb_play(int scoped) {
    if (player.playing) {
        app_panic();
        ed.armed = 0;
        ed.need = 1;
        return;
    }
    if (ed.page == PG_LIVE) {
        nb_launch(ed.song, scoped ? ed.channel : -1);
        return;
    }
    int mode = scoped ? (ed.page == PG_CHAIN ? MODE_CHAIN : MODE_PHRASE) : MODE_SONG;
    if (ed.armed && nb_chosen_phrase() == NB_NONE) {
        if (nb_ensure(&songdata, ed.song, ed.channel, ed.link, 1) < 0) {
            nb_notice("NO FREE PHRASE", "");
            return;
        }
        nb_changed();
    }
    int phrase = nb_chosen_phrase();
    if (mode == MODE_PHRASE && phrase == 255) {
        nb_notice("EMPTY PHRASE", "");
        return;
    }
    uint32_t f = plat_lock();
    nb_start(&player, &songdata, mode, ed.channel, ed.song, ed.link, phrase);
    plat_unlock(f);
    if (!player.playing)
        nb_notice("EMPTY", "REC THEN PLAY A KEY");
    else if (prefs.sync >= CLOCK_USB)
        nb_notice("WAITING FOR CLOCK", "");
    else if (scoped)
        nb_notice(mode == MODE_CHAIN ? "CHAIN LOOP" : "PHRASE LOOP", "");
    ed.need = 1;
}
static void nb_mute(int ch) {
    player.mute ^= 1 << ch;
    nb_notice(chan_names[ch], (player.mute & (1 << ch)) ? "MUTED" : "ON");
}
static void nb_solo(int ch) {
    player.solo = player.solo == ch ? -1 : ch;
    nb_notice(chan_names[ch], player.solo < 0 ? "SOLO OFF" : "SOLO");
}
static void nb_alt_black(int k) {
    if (k < 4)
        nb_channel(k);
    else if (k < 8)
        nb_mute(k - 4);
    else if (k == 8)
        nb_solo(ed.channel);
    else
        nb_history_move(k == 10);
}
static void nb_select_at(int r) {
    int pg = ed.page;
    if (ed.anchor >= 0 && ed.anchor != r && nb_clip_type() != PAGE_CLIP_NONE) {
        ed.range = ed.anchor;
        ed.range_end = r;
        ed.range_page = pg;
    } else {
        ed.range = -1;
        ed.anchor = r;
    }
    nb_select_row(r);
}
static void nb_step_select(int n) {
    int banked = ed.page == PG_SONG || ed.page == PG_LIVE || ed.page == PG_WAVE;
    nb_select_at(banked ? (nb_row() & ~15) + n : n);
}
static void nb_draw_level(int level) {
    // Each white key is one exact DAC level regardless of velocity.
    // Work in a private copy so the audio interrupt sees a complete ramp.
    uint8_t shape[16];
    uint8_t *wave = songdata.wave[ed.wave];
    nb_copy(shape, wave, 16);
    int cursor = ed.pos[PG_WAVE];
    int begin = ed.range < 0 ? cursor : ed.range;
    int end = ed.range < 0 ? cursor : ed.range_end;
    int span = nb_last() - nb_first();
    int old = nb_packed(wave, begin);
    int step = end > begin ? 1 : -1;
    for (int i = 1; i < span; ++i) {
        int point = (old * (span - i) + level * i + span / 2) / span;
        nb_pack(shape, begin + step * i, point);
    }
    nb_pack(shape, end, level);
    for (int i = 0; i < 16; i++) {
        if (shape[i] == wave[i])
            continue;
        uint32_t lock = plat_lock();
        nb_copy(wave, shape, 16);
        plat_unlock(lock);
        songdata.edited[ed.wave >> 4] = 1;
        nb_changed();
        ed.edit_kind = NB_DRAW_WAVE + ed.wave;
        break;
    }
    ed.wave_entry = end + 1;
    ed.toast_end = 0;
    if (ed.range < 0)
        ed.pos[PG_WAVE] = (cursor + prefs.step) & 31;
    ed.need = 1;
}
static void nb_stamp(int n) {
    if (ed.page != PG_PHRASE)
        nb_page(PG_PHRASE);
    int phrase = nb_materialise();
    if (phrase < 0)
        return;
    NbCell *entry = &songdata.phrase[phrase][n];
    if (entry->note)
        *entry = (NbCell){0, 255, 0, 0};
    else
        nb_insert(entry, ed.channel, ed.last[ed.channel], 127);
    ed.row = n;
    ed.knob = 0;
    nb_unmark();
    nb_changed();
}
// Quantise to the closest row of this lane, including wrap into the following
// phrase. Snapshot the lane briefly. Do not seek or run the voice in the UI.
static int nb_record_target(int ch, int *row) {
    if (!player.playing) {
        *row = ed.row;
        return nb_ensure(&songdata, ed.song, ch, ed.link, 1);
    }
    // Leave empty tracks unallocated until the first actual key. Joining is
    // restricted to song playback so that scoped loops and scene mutes survive.
    if (player.mode == MODE_SONG && !player.v[ch].running) {
        uint32_t f = plat_lock();
        int lead = player.focus;
        if (!player.v[lead].running) {
            lead = 0;
            while (lead < 4 && !player.v[lead].running)
                lead++;
        }
        int destination = lead < 4 ? player.v[lead].song : -1;
        plat_unlock(f);
        if (destination < 0 || songdata.song[destination][ch] != NB_NONE)
            return -1;
        if (nb_ensure(&songdata, destination, ch, 0, 1) < 0)
            return -1;
        nb_changed();
        f = plat_lock();
        int started = nb_join_record(&player, &songdata, ch, destination, lead);
        plat_unlock(f);
        if (!started)
            return -1;
    }
    uint32_t lock = plat_lock();
    NbLane *v = &player.v[ch];
    int running = v->running, at = v->row, phrase = v->phrase, chain = v->chain, link = v->link;
    int ahead = v->tick * 2 >= v->duration, song = v->song, mode = player.mode, queued = v->queued;
    int fast = v->fast_queue;
    plat_unlock(lock);
    if (!running || phrase >= 255)
        return -1;
    if (ahead && ++at == 16) {
        at = 0;
        int next = chain < 128 && link < 15 ? songdata.chain[chain][link + 1].phrase : 255;
        if (mode == MODE_LIVE && queued != -1 && (fast || next == 255)) {
            if (queued < 0)
                return -1;
            song = queued;
            chain = songdata.song[song][ch];
            link = 0;
        } else if (mode != MODE_PHRASE) {
            if (next < 255)
                link++;
            else {
                link = 0;
                if (mode == MODE_SONG) {
                    if (song < 255 && songdata.song[song + 1][ch] < 128)
                        song++;
                    else
                        while (song > 0 && songdata.song[song - 1][ch] < 128)
                            song--;
                    chain = songdata.song[song][ch];
                }
            }
        }
        if (chain < 128)
            phrase = songdata.chain[chain][link].phrase;
    }
    if (phrase >= 255)
        return -1;
    if (ch == ed.channel) {
        ed.song = song;
        ed.link = link;
        ed.row = at;
    }
    *row = at;
    return phrase;
}
// Caller holds the audio lock. MIDI output uses the original pitch.
// Gate release and pressure use a physical key number, independent of
// pitch. An octave shift can put two different keys on the same pitch.
static void nb_strike_key(const NbHeldKey *h) {
    nb_key_preview(&player, &songdata, h->channel, h->pitch, h->inst, h->midi, h->velocity, h->table);
    player.v[h->channel].live_key = h->key;
}
static void nb_forget_lane(int ch) {
    int keep = 0;
    for (int i = 0; i < ed.held_count; i++)
        if (ed.held[i].channel != ch)
            ed.held[keep++] = ed.held[i];
    ed.held_count = keep;
}
static void nb_key_release(int key) {
    int keep = 0;
    for (int i = 0; i < ed.held_count; i++)
        if (ed.held[i].key != key)
            ed.held[keep++] = ed.held[i];
    ed.held_count = keep;
    uint32_t f = plat_lock();
    for (int ch = 0; ch < 4; ch++) {
        NbLane *v = player.v + ch;
        if (v->live_key != key)
            continue;
        int restore = !ed.armed && v->active && (v->type == PULSE || v->type == WAVE);
        nb_key_off(&player, key);
        if (restore) {
            // Skip keys lifted in the same scan. A return is an audition,
            // never another entry in step record or live overdub.
            for (int i = ed.held_count - 1; i >= 0; i--) {
                const NbHeldKey *h = &ed.held[i];
                if (h->channel != ch || !(ed.keys & NB_BIT(h->key)))
                    continue;
                int type = nb_type(&songdata, ch, h->inst);
                if (type == PULSE || type == WAVE)
                    nb_strike_key(h);
                break;
            }
        }
        break;
    }
    plat_unlock(f);
}
static void nb_play_key(int ch, int midi, int velocity, int key) {
    int ins = ed.brush[ch];
    int draw = (ed.page == PG_SYNTH || ed.page == PG_WAVE) && !ed.armed && key < 128;
    int word = ed.page == PG_WORD && !ed.armed && key < 128;
    if (draw || word) {
        ch = WAV;
        ins = word ? 64 : ed.brush[ch];
        if (draw && (ins >= 64 || songdata.inst[ins].type != WAVE))
            ins = 2;
    }
    int note = word ? ed.word + 1 : nb_piano(midi, ch, ins);
    if (draw)
        note = nb_note_code(midi, WAVE);
    if (ch == WAV && (draw || nb_type(&songdata, ch, ins) == WAVE))
        ed.wave_pitch = nb_sound_note(note, WAVE);
    ed.last[ch] = note;
    if (ed.armed) {
        int at = 0, id = nb_record_target(ch, &at);
        if (id >= 0) {
            nb_insert(&songdata.phrase[id][at], ch, note, velocity);
            songdata.instrument[ch] = ed.brush[ch];
            if (!player.playing) {
                if (key < 27 && ann_on())
                    read_entry(ch, at, ins, note);
                ed.row = (ed.row + prefs.step) & 15;
            }
            nb_changed();
            nb_unmark();
        } else
            nb_notice(player.playing ? "LANE STOPPED" : "OUT OF SPACE", "");
    }
    if (!ed.armed || prefs.listen || player.playing) {
        uint32_t f = plat_lock();
        int sounding = nb_sound_note(note, draw ? WAVE : nb_type(&songdata, ch, ins));
        int preview = draw ? NB_NONE : ed.page == PG_TABLE ? ed.table : -1;
        NbLane *v = &player.v[ch];
        int level = prefs.velocity ? velocity : 127;
        int type = nb_type(&songdata, ch, ins);
        int remember = key < 27 && !ed.armed && !draw && !word && (type == PULSE || type == WAVE);
        if (!remember || !v->active || v->live_key < 0 || v->live_key >= 27)
            nb_forget_lane(ch);
        if (key < 27) {
            NbHeldKey h = {key, ch, midi, sounding, ins, level, preview};
            if (remember && ed.held_count < 27)
                ed.held[ed.held_count++] = h;
            nb_strike_key(&h);
        } else
            nb_key_preview(&player, &songdata, ch, sounding, ins, key, level, preview);
        if (draw) {
            v->type = WAVE;
            v->voice.type = WAVE;
            v->voice.level = 3;
            v->voice.frame = ed.wave;
            v->voice.play = ed.page == PG_WAVE ? MANUAL : LOOP;
            v->voice.frames = 15;
            v->voice.loop = 0;
            nb_tone_on(v, &songdata, player.user, WAV, midi, player.hw);
        }
        plat_unlock(f);
    }
    ed.need = 1;
}
// Four octaves, each with the same four duty choices. Use the usual
// patch edit path, including live monitoring, undo and saved patch data.
static void nb_pulse_pick(int w, int key, int velocity) {
    int ch = ed.channel;
    int change = (w & 3) - nb_current_inst()->duty;
    ed.knob = 1;
    if (change)
        nb_knob(1, change, 0);
    // While playing, let the sequencer load the change on the next
    // instrument trigger. A stopped instrument can be played immediately.
    if (!player.playing) {
        int saved = ed.last[ch];
        nb_play_key(ch, 36 + 12 * (w >> 2), velocity, key);
        ed.last[ch] = saved;
    }
}
// SEQ on the first WAV instrument row is a sound selector, never a
// recording gesture. Each press auditions at the last played WAV pitch.
// Selecting an animated synth starts at its first frame, as on the
// cartridge. An imported, unaligned start stays intact until edited.
static void nb_wave_set(int frame) {
    int delta = frame - nb_current_inst()->frame;
    ed.toast_end = 0;
    ed.need = 1;
    if (delta) {
        nb_adjust(PAR_FRAME, delta, 0);
        ed.edit_kind = NB_PICK_WAVE + ed.ins;
    }
}
static void nb_wave_pick(int w, int key, int velocity) {
    nb_wave_set(nb_wave_choice(nb_current_inst(), w));
    if (!player.playing)
        nb_play_key(WAV, ed.wave_pitch, velocity, key);
}
// Try the two shift-register lengths side by side. Selecting a
// sound sets the note for the next step entry, leaving the song intact.
static void nb_noise_pick(int w, int key, int velocity) {
    int note = nb_pair_note(w);
    ed.last[NOI] = note;
    ed.toast_end = 0;
    if (!player.playing) {
        uint32_t f = plat_lock();
        nb_forget_lane(NOI);
        nb_key_preview(&player, &songdata, NOI, note, ed.ins, key, prefs.velocity ? velocity : 127, -1);
        plat_unlock(f);
    }
}
static void nb_key_press(int key, int velocity) {
    int w = nb_white(key), b = nb_black(key), ch = ed.channel;
    ed.wave_entry = 0;
    if (ed.page == PG_CHECK) {
        ed.sel_used = 1;
        ed.seq_used = 1;
        nb_check_stop();
        if (w >= 0) {
            check.color = w >= 8;
            nb_check_play(w & 7, (w & 7) == 7);
        }
        if (ann_on())
            read_panel(-1);
        return;
    }
    if (ed.buttons & NB_BIT(B_SEL)) {
        ed.sel_used = 1;
        if (w >= 0)
            nb_step_select(w);
        else
            nb_alt_black(b);
        return;
    }
    if (ed.buttons & NB_BIT(B_SEQ)) {
        ed.seq_used = 1;
        if (w >= 0 && ed.page == PG_WAVE)
            nb_draw_level(w);
        else if (w >= 0 && nb_pulse_keys())
            nb_pulse_pick(w, key, velocity);
        else if (w >= 0 && nb_noise_keys())
            nb_noise_pick(w, key, velocity);
        else if (w >= 0 && nb_wave_keys())
            nb_wave_pick(w, key, velocity);
        else if (w >= 0)
            nb_stamp(w);
        else
            nb_alt_black(b);
        return;
    }
    if (ed.page == PG_LIVE) {
        if (w >= 0) {
            ed.song = (ed.song & ~15) + w;
            nb_launch(ed.song, -1);
        } else
            nb_alt_black(b);
        return;
    }
    if (ed.page == PG_FILES && w >= 0 && w < 4) {
        ed.slot = w;
        ed.confirm = 0;
        return;
    }
    int note = nb_limit(53 + 12 * prefs.octave + key, 1, 127);
    nb_play_key(ch, note, velocity, key);
}
static void nb_tap_tempo(void) {
    uint32_t now = plat_ms(), diff = now - ed.tap_time;
    if (ed.tap_time && diff >= 203u && diff <= 1500u) {
        player.bpm = nb_limit((60000 + (int)diff / 2) / (int)diff, 40, 295);
        songdata.tempo = (uint8_t)player.bpm;
        nb_changed();
        nb_notice("TAP TEMPO", "");
    } else
        nb_notice("TAP GLO AGAIN", "");
    ed.tap_time = now;
}
static void nb_button_press(int b, int alt) {
    int pg = ed.page, ch = ed.channel;
    ed.wave_entry = 0;
    ed.need = 1;
    ed.toast_end = 0;
    if (b != B_SAVE)
        ed.confirm = 0;
    if (b == B_SEL) {
        ed.sel_used = 0;
        ed.anchor = -1;
        ed.alt_time = plat_ms();
        return;
    }
    if (pg == PG_CHECK) {
        if (alt)
            ed.sel_used = 1;
        if (b == B_PLAY) {
            if (check.running)
                nb_check_stop();
            else
                nb_check_play(ed.pos[PG_CHECK], !alt);
            if (ann_on())
                read_panel(-1);
            return;
        }
        if (b == B_GLO) {
            nb_page(PG_MIX);
            return;
        }
        if (b == B_HOME) {
            nb_page(PG_SONG);
            return;
        }
        if (b == B_EDIT) {
            nb_page(PG_PHRASE);
            return;
        }
        if (b == B_SEQ)
            ed.seq_used = 1;
        nb_check_stop();
        if (b != B_SEQ)
            nb_notice("CHIP CHECK", "GLO BACK");
        return;
    }
    if (alt) {
        ed.sel_used = 1;
        switch (b) {
        case B_OCTDN:
        case B_OCTUP:
            nb_history_move(b == B_OCTUP);
            break;
        case B_PLAY:
            nb_play(1);
            break;
        case B_HOME:
            if (pg == PG_SONG) {
                songdata.mark[ed.song >> 3] ^= 1u << (ed.song & 7);
                nb_changed();
                nb_notice("BOOKMARK", ((songdata.mark[ed.song >> 3] >> (ed.song & 7)) & 1) ? "SET" : "OFF");
            } else
                nb_page(PG_HELP);
            break;
        case B_SEQ:
            ed.seq_used = 1;
            ed.armed = 0;
            nb_page(pg == PG_LIVE ? PG_SONG : PG_LIVE);
            break;
        case B_FX:
            if (pg == PG_SYNTH && songdata.synth[ed.wave >> 4].signal == 3) {
                // W.F0 .. W.FF use the same single source across a whole bank.
                ed.source_bank = (ed.wave >> 4) + 1;
                ed.wave = 239 + ed.source_bank;
                nb_copy(ed.source_snapshot, songdata.wave[ed.wave], 16);
                nb_page(PG_WAVE);
            } else
                nb_clear();
            break;
        case B_ENV:
            nb_copy_range();
            break;
        case B_LFO:
            nb_paste();
            break;
        case B_EDIT:
            nb_duplicate();
            break;
        case B_GLO:
            nb_page(pg == PG_MIX ? PG_CHECK : PG_MIX);
            break;
        case B_SAVE:
            nb_page(PG_FILES);
            break;
        case B_ARP:
            if (pg == PG_TABLE && ed.ins < 64) {
                NbInst *v = nb_current_inst();
                v->table = v->table == ed.table ? NB_NONE : ed.table;
                nb_changed();
                nb_notice(v->table == 255 ? "TABLE OFF" : "TABLE LINKED", "");
            } else if (pg == PG_GROOVE) {
                songdata.groove = ed.groove;
                for (int i = 0; i < 4; i++)
                    player.v[i].groove = ed.groove;
                nb_changed();
                nb_notice("GROOVE APPLIED", "");
            } else
                nb_mute(ch);
            break;
        case B_REC:
            if (pg == PG_LIVE)
                nb_launch(-2, ch);
            else {
                int f = nb_ensure(&songdata, ed.song, ch, ed.link, 1);
                if (f >= 0) {
                    NbCell *n = &songdata.phrase[f][ed.row];
                    *n = (NbCell){0, NB_NONE, FX_K, 0};
                    if (ed.armed)
                        ed.row = (ed.row + prefs.step) & 15;
                    nb_changed();
                    nb_notice("K00", "NOTE OFF");
                }
            }
            break;
        }
        return;
    }
    switch (b) {
    case B_FX:
        if (pg == PG_PHRASE) {
            int target = nb_frame_target(0);
            if (target >= 0) {
                ed.wave = target;
                nb_page(PG_WAVE);
                break;
            }
            int patch;
            if (nb_width_target(0, &patch) >= 0) {
                nb_page(PG_INST);
                nb_brush(patch);
                ed.pos[PG_INST] = 0;
                ed.knob = 1;
                break;
            }
            if (nb_sweep_target(0, &patch) >= 0) {
                nb_page(PG_INST);
                nb_brush(patch);
                ed.pos[PG_INST] = 1;
                ed.knob = 3;
                break;
            }
        }
        if (pg == PG_WAVE && ed.source_bank) {
            int bank = ed.source_bank - 1;
            ed.wave = bank * 16;
            nb_page(PG_SYNTH);
            if (songdata.synth[bank].signal == 3) {
                for (int i = 0; i < 16; i++)
                    if (ed.source_snapshot[i] != songdata.wave[240 + bank][i]) {
                        nb_generate(&songdata, bank);
                        songdata.edited[bank] = 1;
                        nb_changed();
                        nb_notice("BANK UPDATED", "");
                        break;
                    }
            }
        } else if ((pg == PG_INST && ed.ins == 64) || pg == PG_WORD)
            nb_page(pg == PG_WORD ? PG_INST : PG_WORD);
        else
            nb_page(pg == PG_SYNTH ? PG_WAVE : PG_SYNTH);
        break;
    case B_ENV:
        if (pg == PG_INST && ed.ins == 64)
            nb_page(PG_WORD);
        else if (pg == PG_INST) {
            int f = nb_chosen_phrase();
            if (f < 255 && songdata.phrase[f][ed.row].note) {
                songdata.phrase[f][ed.row].ins = ed.ins;
                nb_changed();
            }
            nb_page(PG_PHRASE);
        } else
            nb_page(PG_INST);
        break;
    case B_LFO:
        nb_page(PG_GROOVE);
        break;
    case B_EDIT:
        if (pg == PG_PHRASE && nb_chosen_phrase() == NB_NONE) {
            if (nb_materialise() >= 0) {
                nb_changed();
                nb_notice("PHRASE READY", "");
            }
        } else
            nb_page(PG_PHRASE);
        break;
    case B_GLO:
        if (pg == PG_PROJECT)
            nb_tap_tempo();
        else {
            nb_page(PG_PROJECT);
            ed.tap_time = plat_ms();
        }
        break;
    case B_HOME:
        nb_page(PG_SONG);
        break;
    case B_SAVE:
        if (pg == PG_FILES)
            nb_file_action();
        else
            nb_quick_save();
        break;
    case B_ARP:
        if (pg == PG_TABLE)
            ed.bank ^= 1;
        else
            nb_page(PG_TABLE);
        break;
    case B_SEQ:
        if (nb_noise_keys())
            ed.noise_base = nb_limit(((ed.last[NOI] - 1) % 60) & ~7, 0, 52);
        if (pg == PG_WAVE || nb_pulse_keys() || nb_wave_keys())
            history.key = -1;
        ed.seq_used = 0;
        ed.seq_time = plat_ms();
        break;
    case B_PLAY:
        nb_play(0);
        break;
    case B_REC:
        if (pg == PG_LIVE) {
            nb_launch(ed.song, ch);
            break;
        }
        ed.armed = !ed.armed;
        if (ed.armed && pg != PG_PHRASE)
            nb_page(PG_PHRASE);
        nb_notice(ed.armed ? (player.playing ? "LIVE RECORD" : "STEP RECORD") : "RECORD OFF", "");
        break;
    case B_OCTDN:
    case B_OCTUP:
        if (nb_wave_keys() && (ed.buttons & NB_BIT(B_SEQ))) {
            ed.seq_used = 1;
            nb_wave_set(nb_wrap(nb_current_inst()->frame + (b == B_OCTUP ? 16 : -16), 256));
            if (ann_on())
                read_panel(EN_SELECT);
            break;
        }
        if (nb_noise_keys() && (ed.buttons & NB_BIT(B_SEQ))) {
            ed.seq_used = 1;
            int at = ed.noise_base;
            ed.noise_base = b == B_OCTUP ? nb_min(52, (at + 8) & ~7) : at ? (at - 1) & ~7 : 0;
            if (ann_on())
                read_panel(EN_SELECT);
            break;
        }
        if (pg == PG_WAVE && (ed.buttons & NB_BIT(B_SEQ))) {
            ed.seq_used = 1;
            nb_unmark();
            nb_select_row((nb_row() & 15) + (b == B_OCTUP ? 16 : 0));
            if (ann_on())
                read_panel(EN_SELECT);
            break;
        }
        prefs.octave = nb_limit(prefs.octave + (b == B_OCTDN ? -1 : 1), -3, 4);
        ed.file_dirty = 1;
        {
            char o[3] = {prefs.octave < 0 ? '-' : '+',
                         (char)('0' + (prefs.octave < 0 ? -prefs.octave : prefs.octave)), 0};
            nb_notice("OCTAVE", o);
        }
        break;
    }
}
static void nb_turn(int role, int d) {
    ed.wave_entry = 0;
    if ((ed.page == PG_WAVE || nb_pulse_keys() || nb_noise_keys() || nb_wave_keys()) && (ed.buttons & NB_BIT(B_SEQ)))
        ed.seq_used = 1;
    int alt = (ed.buttons & NB_BIT(B_SEL)) != 0;
    ed.need = 1;
    ed.toast_end = 0;
    ed.confirm = 0;
    if (alt)
        ed.sel_used = 1;
    if (nb_wave_keys() && !alt && (ed.buttons & NB_BIT(B_SEQ)) && role == EN_SELECT) {
        const NbInst *v = nb_current_inst();
        nb_wave_set(nb_wrap(v->frame + d * (v->play == MANUAL ? 1 : 16), 256));
        return;
    }
    if (nb_noise_keys() && !alt && (ed.buttons & NB_BIT(B_SEQ)) && role == EN_SELECT) {
        ed.noise_base = nb_limit(ed.noise_base + d, 0, 52);
        return;
    }
    if (ed.page == PG_CHECK) {
        nb_check_stop();
        if (role == EN_SELECT || role == EN_PRESET || role == EN_K1) {
            nb_select_row(nb_row() + d);
            check.id = nb_row();
        } else if (role == EN_ALGO || role == EN_K1 + 1)
            check.color = d > 0;
        else if (role == EN_K1 + 2)
            check.amp = nb_limit(check.amp + d, 0, NB_AMPS - 1);
        else if (d > 0)
            nb_check_play(nb_row(), 0);
        return;
    }
    if (role == EN_SELECT) {
        if (ed.page == PG_WAVE && alt && ed.anchor >= 0) {
            // Extend a selection through the midpoint of the wave.
            nb_select_at(nb_limit(nb_row() + d, 0, 31));
            return;
        }
        if (ed.page == PG_SONG && alt) {
            for (int i = 1; i < 256; i++) {
                int r = nb_wrap(ed.song + (d > 0 ? i : -i), 256);
                if (songdata.mark[r >> 3] & (1 << (r & 7))) {
                    nb_select_row(r);
                    return;
                }
            }
        }
        nb_unmark();
        nb_select_row(nb_row() + d * (alt ? 4 : 1));
    } else if (role == EN_ALGO) {
        if (alt) {
            nb_adjust(PAR_TEMPO, d, 0);
            ed.edit_kind = 0x7800000;
        } else
            nb_channel(ed.channel + d);
    } else if (role == EN_PRESET) {
        if (alt) {
            nb_adjust(PAR_STEP, d, 0);
            nb_notice("RECORD STRIDE", "");
        } else
            nb_turn_preset(d);
    } else {
        nb_knob(role - EN_K1, d, alt);
        if (ed.page == PG_WAVE && player.v[WAV].live_key >= 0) {
            uint32_t lock = plat_lock();
            NbTone *tone = &player.v[WAV].tone;
            if (tone->frame != ed.wave)
                nb_wave_load(tone, ed.wave, nb_wave_latched(tone, &songdata));
            plat_unlock(lock);
        }
    }
}
static void nb_midi(void) {
    uint32_t packet;
    int port;
    for (int n = 0; n < 48 && plat_midi_in(&packet, &port); n++) {
        int s = (packet >> 8) & 255, a = (packet >> 16) & 127, b = (packet >> 24) & 127;
        int ch = prefs.midi_track ? (s & 3) : ed.channel;
        if (ed.page == PG_CHECK) {
            if (s == 0xfc || ((s & 240) == 0xb0 && (a == 120 || a == 123)))
                nb_check_stop();
            continue;
        }
        if (s >= 0xf8) {
            if (!((prefs.sync == CLOCK_USB && port == PORT_USB) ||
                  (prefs.sync == CLOCK_TRS && port == PORT_TRS)))
                continue;
            if (s == 0xfc)
                app_panic();
            if (s == 0xfa || (s == 0xfb && !player.playing)) {
                uint32_t f = plat_lock();
                nb_start(&player, &songdata, MODE_SONG, ed.channel, ed.song, 0, 0);
                plat_unlock(f);
            }
            if (s == 0xf8) {
                uint32_t f = plat_lock();
#ifdef PLAT_HOST
                nb_pulse(&player, &songdata);
#else
                nb_pulse_at(&player, nb_clock_frame(block_frame, block_t24, plat_midi_in_t24()));
#endif
                plat_unlock(f);
            }
            ed.need = 1;
            continue;
        }
        if (prefs.midi_track && (s & 15) > 3)
            continue;
        int key = 128 + ((s & 15) * 128) + a + port * 2048;
        switch (s & 240) {
        case 0x90:
            if (b) {
                nb_play_key(ch, a, b, key);
                break;
            }
            // fall through
        case 0x80: {
            uint32_t f = plat_lock();
            nb_key_off(&player, key);
            plat_unlock(f);
            break;
        }
        case 0xc0:
            if (a <= 64) {
                ed.brush[ch] = a;
                if (ch == ed.channel)
                    nb_brush(a);
            }
            break;
        case 0xd0:
            if (prefs.pressure) {
                uint32_t f = plat_lock();
                nb_pressure(player.v + ch, ch, a);
                plat_unlock(f);
            }
            break;
        case 0xe0: {
            uint32_t f = plat_lock();
            player.v[ch].wheel = ((b * 128 + a) - 8192) / 16;
            if (player.v[ch].active)
                nb_tone_pitch(&player.v[ch], ch);
            plat_unlock(f);
            break;
        }
        case 0xb0:
            if (a == 120 || a == 123)
                app_panic();
            if (a == 7) {
                songdata.gain[ch] = (uint8_t)(b * 15 / 127);
                nb_changed();
            }
            if (a == 10) {
                songdata.pan[ch] = b < 42 ? 1 : b > 85 ? 2 : 3;
                nb_changed();
            }
            if (a >= 20 && a < 24) {
                uint8_t *x = &songdata.gain[a - 20];
                *x = b * 15 / 127;
                nb_changed();
            }
            break;
        }
        ed.need = 1;
    }
}
static void nb_leds(void) {
    static const int page_led[] = {B_HOME, B_SEQ, B_EDIT, B_ENV,  B_ARP, B_LFO, B_FX, B_FX,
                                   B_GLO,  B_GLO, B_SEQ,  B_SAVE, B_ENV, B_SEL, B_GLO};
    NbLane *v = &player.v[ed.channel];
    uint32_t buttons = ed.buttons | NB_BIT(page_led[ed.page]);
    uint32_t dim = (1u << NB) - 1u, keys = ed.keys, soft = 0, mid = 0;
    int shift = ed.buttons & (NB_BIT(B_SEL) | NB_BIT(B_SEQ));
    if (ed.dirty || ed.file_dirty)
        buttons |= NB_BIT(B_SAVE);
    if (ed.page == PG_CHECK) {
        int active = check.running ? check.id : ed.pos[PG_CHECK];
        for (int i = 0; i < 16; i++) {
            uint32_t bit = NB_BIT(whitekeys[i]);
            if ((i >> 3) == check.color) {
                if ((i & 7) == active || ((i & 7) == 7 && check.all && check.running))
                    keys |= bit;
                else
                    mid |= bit;
            } else
                soft |= bit;
        }
        if (check.running)
            buttons |= LED_PLAY_GREEN;
        plat_lights(buttons, keys, dim & ~NB_BIT(B_PLAY), soft, 1);
        plat_lights_mid(0, mid);
        return;
    }
    if (ed.armed)
        buttons |= NB_BIT(B_REC);
    if (player.playing) {
        buttons |= ed.armed ? NB_BIT(B_PLAY) : LED_PLAY_GREEN;
        dim &= ~NB_BIT(B_PLAY);
    }
    if (prefs.octave)
        buttons |= NB_BIT(prefs.octave < 0 ? B_OCTDN : B_OCTUP);
    int pg = ed.page;
    if (nb_wave_keys() && shift == NB_BIT(B_SEQ)) {
        int picked = nb_wave_index(nb_current_inst());
        buttons &= ~(NB_BIT(B_OCTDN) | NB_BIT(B_OCTUP));
        for (int i = 0; i < 16; i++) {
            uint32_t bit = NB_BIT(whitekeys[i]);
            if (i == picked)
                keys |= bit;
            else if (!(i & 3))
                mid |= bit;
            else
                soft |= bit;
        }
    } else if (nb_noise_keys() && shift == NB_BIT(B_SEQ)) {
        for (int i = 0; i < 16; i++) {
            uint32_t bit = NB_BIT(whitekeys[i]);
            int note = nb_pair_note(i);
            if (ed.last[NOI] == note)
                keys |= bit;
            else if (ed.last[NOI] == nb_pair_note(i ^ 1))
                mid |= bit;
            else if (!(i & 1))
                soft |= bit;
        }
    } else if (nb_pulse_keys() && shift == NB_BIT(B_SEQ)) {
        int duty = nb_current_inst()->duty;
        for (int i = 0; i < 16; i++) {
            uint32_t bit = NB_BIT(whitekeys[i]);
            if ((i & 3) == duty)
                keys |= bit;
            else if (!(i & 3))
                mid |= bit;
            else
                soft |= bit;
        }
    } else if (pg == PG_WAVE) {
        int cursor = nb_row(), bank = cursor & 16;
        const uint8_t *wave = songdata.wave[ed.wave];
        int draw = shift == NB_BIT(B_SEQ);
        int written = ed.wave_entry ? ed.wave_entry - 1 : cursor;
        int level = nb_packed(wave, written);
        if (draw) {
            buttons &= ~(NB_BIT(B_OCTDN) | NB_BIT(B_OCTUP));
            buttons |= NB_BIT(bank ? B_OCTUP : B_OCTDN);
        }
        // With SEQ, the row of lights becomes a 4-bit level meter.
        // Otherwise the lights show the current half and any selection.
        for (int i = 0; i < 16; ++i) {
            uint32_t bit = NB_BIT(whitekeys[i]);
            int n = bank + i;
            if (draw) {
                if (i == level)
                    keys |= bit;
                else if (i < level)
                    mid |= bit;
                else
                    soft |= bit;
            } else if (n == cursor || n == ed.range)
                keys |= bit;
            else if (ed.range >= 0) {
                if (n >= nb_first() && n <= nb_last())
                    mid |= bit;
                else
                    soft |= bit;
            } else {
                int point = nb_packed(wave, n);
                if (point >= 8)
                    mid |= bit;
                else if (point || shift)
                    soft |= bit;
            }
        }
    } else if (pg == PG_LIVE || pg == PG_SONG || pg == PG_PHRASE || pg == PG_CHAIN || pg == PG_TABLE ||
               pg == PG_GROOVE || shift) {
        int f = nb_chosen_phrase(), c = nb_chosen_chain();
        for (int i = 0; i < 16; i++) {
            uint32_t bit = NB_BIT(whitekeys[i]);
            int on = 0;
            if (pg == PG_LIVE || pg == PG_SONG) {
                int row = (ed.song & ~15) + i;
                on = songdata.song[row][ed.channel] < 128;
                if (pg == PG_LIVE)
                    for (int ch = 0; ch < 4; ch++)
                        if (songdata.song[row][ch] < 128)
                            on = 1;
            } else if (pg == PG_CHAIN && c < 128)
                on = songdata.chain[c][i].phrase < 255;
            else if (pg == PG_TABLE) {
                NbTableCell *r = &songdata.table[ed.table][i];
                on = r->env || r->transpose || r->fx || r->fx2;
            } else if (pg == PG_GROOVE)
                on = songdata.grooves[ed.groove][i] != 0;
            else if (f < 255)
                on = songdata.phrase[f][i].note != 0;
            if (on)
                mid |= bit;
            else if (!(i & 3) || shift)
                soft |= bit;
        }
        if (pg == PG_TABLE && !shift && v->active && v->table == ed.table) {
            int current = (ed.bank ? v->table_right : v->table_row) - 1;
            keys |= NB_BIT(whitekeys[current & 15]);
        } else if (pg != PG_TABLE && v->running && !shift) {
            int r = pg == PG_CHAIN ? v->link : pg == PG_SONG || pg == PG_LIVE ? (v->song & 15) : v->row;
            keys |= NB_BIT(whitekeys[r & 15]);
        } else
            keys |= NB_BIT(whitekeys[nb_row() & 15]);
    }
    if (shift || pg == PG_LIVE || pg == PG_MIX) {
        for (int i = 0; i < 4; i++) {
            if (i == ed.channel)
                keys |= NB_BIT(blackkeys[i]);
            else
                mid |= NB_BIT(blackkeys[i]);
            if (player.mute & (1 << i))
                keys |= NB_BIT(blackkeys[4 + i]);
            else
                soft |= NB_BIT(blackkeys[4 + i]);
        }
        if (player.solo >= 0)
            keys |= NB_BIT(blackkeys[8]);
        if (history.cursor > 0)
            mid |= NB_BIT(blackkeys[9]);
        if (history.count > history.cursor)
            mid |= NB_BIT(blackkeys[10]);
    }
    plat_lights(buttons, keys, dim, soft, 1);
    plat_lights_mid(0, mid);
}
static void nb_inputs(void) {
    uint32_t old = ed.buttons, btn = plat_buttons();
    ed.buttons = btn;
    uint32_t down = (btn & ~old), up = (old & ~btn);
    if (down & NB_BIT(B_SEL))
        nb_button_press(B_SEL, 0);
    for (int b = 0; b < NB; b++)
        if (b != B_SEL && (down & NB_BIT(b)))
            nb_button_press(b, (btn & NB_BIT(B_SEL)) != 0);
    for (int i = 0; i < NE; i++) {
        int d = plat_enc(i);
        if (d) {
            nb_turn(i, nb_limit(d, -512, 512));
            if (ann_on() && (!ed.toast_end || i == EN_PRESET))
                read_panel(i);
        }
    }
    touch_poll();
    uint32_t keys = touch_keys(), change = keys ^ ed.keys;
    ed.keys = keys;
    if (change) {
        for (int k = 0; k < 27; k++)
            if ((change & ~keys) & NB_BIT(k))
                nb_key_release(k);
        for (int k = 0; k < 27; k++)
            if ((change & keys) & NB_BIT(k)) {
                int vel = touch_vel(k);
                nb_key_press(k, vel ? vel : 100);
            }
        if (ann_on() && (change & keys) && (btn & (NB_BIT(B_SEL) | NB_BIT(B_SEQ))) && !ed.toast_end)
            read_panel(EN_SELECT);
        ed.need = 1;
    }
    if (up & NB_BIT(B_SEQ)) {
        ed.wave_entry = 0;
        if (!ed.seq_used)
            nb_page(PG_CHAIN);
        ed.seq_time = 0;
    }
    if (up & NB_BIT(B_SEL)) {
        if (!ed.sel_used) {
            if (ed.page == PG_HELP)
                nb_page(ed.previous == PG_HELP ? PG_PHRASE : ed.previous);
            else
                nb_page(PG_HELP);
        }
        ed.anchor = -1;
        ed.alt_time = 0;
    }
    if (up)
        ed.need = 1;
    nb_midi();
    nb_remember();
}
void app_input_only(void) {
    if (!paused_dsp)
        nb_inputs();
}
void app_ui_init(void) {
    touch_on(1);
    plat_backlight(prefs.bright);
    nb_force();
    nb_leds();
    nb_display();
}
void app_frame(void) {
    nb_inputs();
    uint32_t now = plat_ms();
    if (ed.keys && prefs.pressure) {
        for (int ch = 0; ch < 4; ch++) {
            NbLane *v = &player.v[ch];
            int key = v->live_key;
            if (key < 0 || key >= 27 || !(ed.keys & NB_BIT(key)))
                continue;
            int pressure = touch_pressure(key);
            if (v->pressure != pressure) {
                uint32_t f = plat_lock();
                if (v->live_key == key)
                    nb_pressure(v, ch, pressure);
                plat_unlock(f);
            }
        }
    }
    if (ed.toast_end && (int32_t)(now - ed.toast_end) >= 0) {
        ed.toast_end = 0;
        ed.need = 1;
    }
    if (ed.confirm && (int32_t)(now - ed.confirm_end) >= 0) {
        ed.confirm = 0;
        ed.need = 1;
    }
    if (ed.revision != player.rev) {
        ed.need = 1;
        ed.revision = player.rev;
        NbLane *v = &player.v[ed.channel];
        if (prefs.autofollow && v->running && !ed.armed && ed.range < 0) {
            ed.song = v->song;
            ed.link = v->link;
            ed.row = v->row;
        }
    }
    int pot = (int)plat_master();
    if (pot > ed.pot + 30 || pot < ed.pot - 30) {
        ed.pot = pot;
        ed.need = 1;
        ed.last_disp = now + 600u;
    }
    if (ed.last_disp && (int32_t)(now - ed.last_disp) >= 0) {
        ed.last_disp = 0;
        ed.need = 1;
    }
    if (ed.page == PG_CHECK && ed.pos[PG_CHECK] != check.id) {
        ed.pos[PG_CHECK] = check.id;
        ed.need = 1;
    }
    if (ed.played != player.playing) {
        ed.need = 1;
        ed.played = player.playing;
        if (ann_on() && !ed.toast_end)
            ann_say(ed.played ? "Playing" : "Stopped", 0, ANN_NOW);
    }
    int visual = (ed.page == PG_INST && ed.channel == NOI && player.v[NOI].active) ||
                 (nb_wave_keys() && (ed.buttons & NB_BIT(B_SEQ)) && player.v[WAV].active);
    uint32_t refresh = ed.page == PG_TABLE && player.v[ed.channel].active   ? 33u
                       : ed.page == PG_MIX || ed.page == PG_CHECK || visual ? 50u
                                                                            : 400u;
    if (now - ed.drew_ms >= refresh)
        ed.need = 1;
    if (ann_on() && ann_where())
        read_panel(-1);
    ann_tick(now);
    nb_leds();
    if (ed.need)
        nb_display();
}
