// SPDX-License-Identifier: MPL-2.0
// A text equivalent of the current controls. Read only the selected row.
// This runs on demand in the panel loop, never in the sound callback.
enum { READ_MAX = 232 };
static const char *const read_track[] = {"Pulse 1", "Pulse 2", "Wave", "Noise"};
static const char *const read_page[] = {"Song",   "Chain", "Phrase", "Instrument", "Table",
                                        "Groove", "Synth", "Wave",   "Project",    "Mixer",
                                        "Live",   "Files", "Word",   "Help",       "Chip check"};
typedef struct {
    int used;
    char text[READ_MAX + 1];
} NbLine;
static void say_word(NbLine *line, const char *s) {
    if (!s || !*s || line->used >= READ_MAX)
        return;
    if (line->used && line->text[line->used - 1] != ' ')
        line->text[line->used++] = ' ';
    while (*s && line->used < READ_MAX) {
        unsigned c = (unsigned char)*s++;
        if (c < 32 || c > 126 || (c == ' ' && (!line->used || line->text[line->used - 1] == ' ')))
            continue;
        line->text[line->used++] = (char)c;
    }
    line->text[line->used] = 0;
}
static void say_fixed(NbLine *line, const char *s, int len) {
    char name[9];
    nb_strn(name, s, nb_min(len, 8));
    say_word(line, name);
}
static void say_number(NbLine *line, const char *label, int n) {
    char s[16];
    say_word(line, label);
    nb_int(s, n);
    say_word(line, s);
}
static void say_hex(NbLine *line, const char *label, int value) {
    char s[3];
    say_word(line, label);
    nb_hex(s, value);
    say_word(line, s);
}
static void say_ref(NbLine *line, const char *label, int value) {
    if (value == NB_NONE) {
        say_word(line, label);
        say_word(line, "empty");
    } else
        say_hex(line, label, value);
}
static void say_command(NbLine *line, int fx, int arg, int kit) {
    char s[4] = {nb_commands[fx], 0, 0, 0};
    if (!fx) {
        say_word(line, "no command");
        if (arg)
            say_hex(line, "value", arg);
        return;
    }
    nb_hex(s + 1, arg);
    say_word(line, s);
    if (fx == FX_F) {
        int target = nb_frame_target(0);
        if (target >= 0) {
            char label[40];
            say_word(line, "WAVE FRAME");
            nb_frame_hint(arg, target, label);
            say_word(line, label);
            return;
        }
    }
    if (fx == FX_W && ed.channel < WAV) {
        int patch, from;
        int target = nb_width_target(&from, &patch);
        say_word(line, "PULSE WIDTH");
        if (target >= 0) {
            say_word(line, width_name[from]);
            say_word(line, "to");
        }
        say_word(line, width_name[arg & 3]);
        if (target >= 0)
            say_hex(line, "FX PATCH", patch);
        return;
    }
    if (fx == FX_S) {
        int patch;
        int reg = nb_sweep_target(0, &patch);
        if (reg >= 0) {
            char label[40];
            nb_sweep_label(reg, label);
            say_word(line, "PU1 SWEEP");
            say_word(line, label);
            say_hex(line, "FX PATCH", patch);
            return;
        }
    }
    if (nb_resync_cmd(fx, arg)) {
        char label[40];
        say_word(line, "RESYNC");
        nb_resync_tip(label, arg);
        say_word(line, label);
        return;
    }
    say_word(line, nb_fx_name[fx]);
    if (fx == FX_B) {
        char label[40];
        nb_chance_tip(label, arg, kit);
        say_word(line, label);
    }
}
static void say_note(NbLine *line, int ch, int id, int note) {
    char s[12];
    int type = nb_type(&songdata, ch, id);
    if (!note) {
        say_word(line, "blank");
    } else if (type == KIT) {
        NbInst *v = &songdata.inst[id];
        say_fixed(line, nb_hit_name(player.user, v->kit[0], note >> 4), 3);
        say_fixed(line, nb_hit_name(player.user, v->kit[1], note & 15), 3);
    } else if (note == NB_CUT) {
        say_word(line, "cut");
    } else {
        nb_name(s, note, type);
        if (type != SPEECH && (s[1] == '#' || s[1] == '-')) {
            say_fixed(line, s, 1);
            say_word(line, s[1] == '#' ? "sharp" : "minus");
            say_word(line, s + 2);
        } else
            say_word(line, s);
    }
}
static void read_entry(int ch, int row, int id, int note) {
    NbLine out = {0};
    say_word(&out, read_track[ch]);
    say_hex(&out, "wrote row", row);
    say_note(&out, ch, id, note);
    say_hex(&out, "instrument", id);
    ann_later(out.text, ANN_NOW, 65, plat_ms());
}
static void read_phrase(NbLine *out, int focus) {
    int ch = ed.channel, f = nb_chosen_phrase(), id = ed.brush[ch];
    if (f == NB_NONE) {
        say_word(out, "Empty phrase");
        say_hex(out, "patch", id);
        return;
    }
    NbCell *cells = songdata.phrase[f];
    for (int i = 0; i <= ed.row; i++)
        if (cells[i].ins != NB_NONE)
            id = cells[i].ins;
    NbCell cell = cells[ed.row];
    if (focus < 0 || focus == 0)
        say_note(out, ch, id, cell.note);
    if (focus < 0 || focus == 1) {
        if (cell.ins == NB_NONE)
            say_word(out, "no instrument");
        else
            say_hex(out, "instrument", cell.ins);
    }
    if (focus < 0 || focus >= 2)
        say_command(out, cell.fx, cell.arg, nb_type(&songdata, ch, id) == KIT);
}
static void read_mixer(NbLine *out, int row, int focus) {
    static const char *const names[] = {"Level", "Routing", "Mute", "Solo"};
    say_word(out, names[row]);
    for (int c = 0; c < 4; c++) {
        if (focus >= 0 && c != focus)
            continue;
        say_word(out, read_track[c]);
        if (!row)
            say_number(out, 0, songdata.gain[c]);
        else if (row == 1)
            say_word(out, nb_pan_names[songdata.pan[c]]);
        else if (row == 2)
            say_word(out, player.mute & (1 << c) ? "on" : "off");
        else
            say_word(out, player.solo == c ? "on" : "off");
    }
    if (focus < 0) {
        say_word(out, "Amp");
        say_word(out, nb_amp_names[songdata.amp]);
    }
}
static void read_controls(NbLine *out, int role) {
    int p = ed.page, row = nb_row(), ch = ed.channel;
    int focus = role >= EN_K1 ? role - EN_K1 : -1;
    int sel = !!(ed.buttons & NB_BIT(B_SEL));
    if (p == PG_CHECK) {
        int id = check.id;
        const NbReading *r = readings + id;
        say_word(out, check.color ? "CGB" : "DMG");
        say_number(out, "White key", id + 1 + check.color * 8);
        say_word(out, read_track[r->channel]);
        say_word(out, r->name);
        say_word(out, r->label);
        say_word(out, "Amp");
        say_word(out, nb_amp_names[check.amp]);
        say_word(out, check.running ? (check.all ? "Playing all" : "Playing one") : "Ready");
        if (role < 0)
            say_word(out, "Play all or stop. Black key stops. Global returns to mixer.");
        return;
    }
    if (role == EN_ALGO && sel) {
        say_number(out, "Tempo", player.bpm);
        return;
    }
    if (role == EN_PRESET && sel) {
        say_number(out, "Record stride", prefs.step);
        return;
    }
    if (role == EN_PRESET && (p == PG_PHRASE || p == PG_INST)) {
        say_hex(out, "Patch", ed.ins);
        if (ed.ins < 64)
            say_fixed(out, nb_current_inst()->name, 5);
        else
            say_word(out, "speech");
        return;
    }
    if (nb_wave_keys() && !sel && (ed.buttons & NB_BIT(B_SEQ)) &&
        (role < 0 || role == EN_SELECT || role == EN_K1 + 2)) {
        const NbInst *v = nb_current_inst();
        char pitch[4];
        nb_note_label(pitch, nb_note_code(ed.wave_pitch, WAVE), WAVE);
        say_word(out, v->play == MANUAL ? "Frame keys" : "Synth keys");
        say_word(out, wave_mode[v->play]);
        say_number(out, "white key", nb_wave_index(v) + 1);
        say_hex(out, "bank", v->frame >> 4);
        say_hex(out, "start frame", v->frame);
        say_word(out, pitch);
        if (role < 0)
            say_word(out, "White keys set the patch. Octave changes banks. Knob three changes play mode.");
        return;
    }
    if (nb_noise_keys() && !sel && (ed.buttons & NB_BIT(B_SEQ))) {
        int note = ed.last[NOI];
        char label[4];
        nb_note_label(label, note, NOISE);
        say_hex(out, "Noise pairs", ed.noise_base);
        say_hex(out, "through", ed.noise_base + 7);
        say_word(out, nb_current_inst()->safe ? "safe" : "free");
        say_word(out, note > 60 ? "Selected short" : "Selected long");
        say_word(out, label);
        say_hex(out, "NR43", nb_noise_shape(note));
        int offset = (note - 1) % 60 - ed.noise_base;
        if (offset >= 0 && offset < 8)
            say_number(out, "white key", 2 * offset + 1 + (note > 60));
        if (role < 0)
            say_word(out, "Odd keys long, even short. Octave for banks. Select moves one pair.");
        return;
    }
    if (nb_pulse_keys() && !sel && (ed.buttons & NB_BIT(B_SEQ))) {
        say_hex(out, "Patch", ed.ins);
        say_word(out, "Pulse width");
        say_word(out, width_name[nb_current_inst()->duty]);
        if (role < 0)
            say_word(out, "White keys in groups of four from C2 to C5. Choose 12.5, 25, 50 or 75 percent.");
        return;
    }
    if (p == PG_WAVE && ed.wave_entry && (role == EN_SELECT || role < 0)) {
        if (ed.range >= 0)
            say_hex(out, "Ramp from", ed.range);
        say_hex(out, "Wrote sample", ed.wave_entry - 1);
        say_number(out, "level", nb_packed(songdata.wave[ed.wave], ed.wave_entry - 1));
        if (ed.range < 0)
            say_hex(out, "next", row);
        return;
    }
    if (p == PG_HELP) {
        for (int i = 0; i < 9; i++)
            say_word(out, nb_help_pages[row][i]);
        return;
    }
    if (p == PG_MIX) {
        read_mixer(out, row, focus);
        return;
    }
    if (focus < 0) {
        int id = nb_object_id();
        if (p != PG_SONG && p != PG_LIVE && id >= 0) {
            if ((p == PG_PHRASE || p == PG_CHAIN) && id == NB_NONE)
                say_word(out, "unassigned");
            else
                say_hex(out, 0, id);
        }
        if (p == PG_INST && ed.ins < 64)
            say_fixed(out, nb_current_inst()->name, 5);
        if (p == PG_INST || p == PG_SYNTH || p == PG_PROJECT)
            say_number(out, "group", row + 1);
        else if (p != PG_FILES) {
            say_word(out, read_track[ch]);
            if (nb_is_muted(ch))
                say_word(out, "muted");
            if (player.solo == ch)
                say_word(out, "solo");
            say_hex(out, p == PG_WAVE ? "sample" : "row", row);
            if (ed.range >= 0) {
                say_hex(out, "selected", nb_first());
                say_hex(out, "to", nb_last());
            }
        }
    }
    switch (p) {
    case PG_SONG:
    case PG_LIVE:
        if (songdata.mark[row >> 3] & (1 << (row & 7)))
            say_word(out, "bookmark");
        for (int i = 0; i < 4; i++) {
            if (focus >= 0 && i != focus)
                continue;
            say_ref(out, read_track[i], songdata.song[row][i]);
            if (p == PG_LIVE) {
                int queued = player.v[i].queued;
                if (queued == -2)
                    say_word(out, "stop queued");
                else if (queued >= 0)
                    say_hex(out, "queued", queued);
            }
        }
        break;
    case PG_CHAIN: {
        int chain = nb_chosen_chain();
        if (chain == NB_NONE)
            say_word(out, "empty chain");
        else {
            NbLink t = songdata.chain[chain][row];
            if (focus < 0 || focus == 0)
                say_ref(out, "phrase", t.phrase);
            if (focus < 0 || focus == 1)
                say_number(out, "transpose", t.transpose);
            if (focus == 2)
                say_ref(out, "chain", chain);
            if (focus == 3)
                say_number(out, "tempo", player.bpm);
        }
        break;
    }
    case PG_PHRASE:
        read_phrase(out, focus);
        break;
    case PG_TABLE: {
        NbTableCell *t = &songdata.table[ed.table][row];
        if (focus < 0 || focus == 0) {
            if ((t->env & 15) == 15)
                say_hex(out, "envelope jump", t->env >> 4);
            else
                say_hex(out, "envelope", t->env);
        }
        if (focus < 0 || focus == 1)
            say_number(out, "transpose", t->transpose);
        if (focus < 0 || (focus >= 2 && !ed.bank)) {
            say_word(out, ed.bank ? "A" : "A selected");
            say_command(out, t->fx, t->arg, 0);
        }
        if (focus < 0 || (focus >= 2 && ed.bank)) {
            say_word(out, ed.bank ? "B selected" : "B");
            say_command(out, t->fx2, t->arg2, 0);
        }
        break;
    }
    case PG_GROOVE: {
        uint8_t *g = songdata.grooves[ed.groove];
        if (focus == 1) {
            say_number(out, "swing", g[row & 14]);
            say_number(out, "and", g[row | 1]);
        } else if (focus == 2)
            say_hex(out, "default groove", songdata.groove);
        else if (focus == 3)
            say_number(out, "tempo", player.bpm);
        else if (g[row])
            say_number(out, "ticks", g[row]);
        else
            say_word(out, "end");
        break;
    }
    case PG_WAVE:
        if (focus == 1)
            say_hex(out, "frame", ed.wave);
        if (focus == 2)
            say_word(out, "bias");
        if (focus == 3)
            say_word(out, "rotate");
        say_number(out, "level", nb_packed(songdata.wave[ed.wave], row));
        break;
    case PG_WORD: {
        NbWord *w = &songdata.word[ed.word];
        say_fixed(out, w->name, 4);
        say_word(out, w->phone[row] ? nb_phones[w->phone[row]] : "word end");
        say_number(out, "duration", w->duration[row]);
        if (focus >= 2)
            say_number(out, "character", ed.which_char + 1);
        break;
    }
    default:
        if (p == PG_FILES) {
            say_fixed(out, songdata.title, 8);
            if (ed.dirty)
                say_word(out, "unsaved");
        }
        for (int k = 0; k < 4; k++) {
            int id = nb_parameter(p, row, k);
            char buf[16];
            if (focus >= 0 && k != focus)
                continue;
            if (!id) {
                if (focus >= 0)
                    say_word(out, "unused");
                continue;
            }
            if (p == PG_FILES && id == PAR_SLOT) {
                say_word(out, "Slot");
                say_word(out, nb_fmt(buf, id));
                uint8_t header[16];
                if (plat_file_size(&nb_files[ed.slot]) == (int)sizeof(NbProject) &&
                    !plat_file_read(&nb_files[ed.slot], 0, header, sizeof header))
                    say_fixed(out, (const char *)header + 8, 8);
                else
                    say_word(out, "empty");
                if (ed.slot == prefs.slot)
                    say_word(out, "current");
                continue;
            }
            say_word(out, nb_param_name[id]);
            say_word(out, nb_fmt(buf, id));
            if (id == PAR_SWEEP && ed.channel == PU1) {
                char label[40];
                nb_sweep_label(nb_param_value(id) ^ 127, label);
                say_word(out, label);
            }
        }
    }
}
static void read_description(NbLine *out, int role) {
    if (role < EN_K1 && role != EN_PRESET)
        say_word(out, read_page[ed.page]);
    read_controls(out, role);
    if (role < 0 && ed.page != PG_HELP && ed.page != PG_CHECK) {
        if (ed.toast_end)
            say_word(out, ed.message);
        say_word(out, player.playing ? "Playing" : "Stopped");
        if (ed.armed)
            say_word(out, "Record armed");
        say_number(out, "Tempo", player.bpm);
    }
}
static void read_panel(int role) {
    NbLine out = {0};
    read_description(&out, role);
    if (role >= 0)
        ann_later(out.text, ANN_NOW, 80, plat_ms());
    else
        ann_say(out.text, 0, ANN_NOW);
}
