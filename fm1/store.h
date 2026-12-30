// SPDX-License-Identifier: MPL-2.0
// Four project files and a user sample bank. Each is an A/B pair with a checked
// payload and a commit header written last by the platform. No raw flash writes.
// Keep clear of the board autosave, staging sectors, globals and
// pre-populated areas in the simulator.
enum { KIT_COPY_A = 0xe7000u, KIT_COPY_B = 0xf2000u, KIT_AREA = 0x5000u };
static const plat_file_t nb_files[] = {{0x97000u, 0x9f000u, 0x8000u},
                                       {0xa7000u, 0xaf000u, 0x8000u},
                                       {0xb7000u, 0xbf000u, 0x8000u},
                                       {0xc7000u, 0xcf000u, 0x8000u},
                                       {KIT_COPY_A, KIT_COPY_B, KIT_AREA}};
static const char *const nb_filenames[] = {"A.nib", "B.nib", "C.nib", "D.nib", "user.nbk"};
static uint32_t nb_file_len(int i) {
    return i == NB_SLOTS ? sizeof(NbKit) : sizeof(NbProject);
}
// One complete 0x3fa0-byte sample bank plus names and CRC exceeds four
// sectors. Use two five-sector files in the board's XDATA1 window. The
// loader reserves the first eight bytes of the last page of every sector.
// Leave them erased in both copies, even partway through a transfer. The
// platform adds its own header before this payload. The fifth sector only
// contains the tail. The wire file remains contiguous, independent of flash.
enum {
    KIT_WINDOWS = 4,
    KIT_GUARD = 8,
    KIT_PHYSICAL = sizeof(NbKit) + KIT_WINDOWS * KIT_GUARD,
    KIT_FIRST_GAP = 0xf00 - PLAT_FILE_HEAD
};
typedef char
    nb_kit_fits[(KIT_PHYSICAL < 4 * 4096 + KIT_FIRST_GAP && KIT_PHYSICAL > 4 * 4096 - PLAT_FILE_HEAD &&
                 KIT_COPY_A >= PLAT_XDATA1_LO && KIT_COPY_A + KIT_AREA <= KIT_COPY_B &&
                 KIT_COPY_B + KIT_AREA <= PLAT_XDATA1_HI && KIT_PHYSICAL + PLAT_FILE_HEAD <= KIT_AREA)
                    ? 1
                    : -1];
static union {
    NbKit kit;
    uint8_t wire[KIT_PHYSICAL];
} kit_work PLAT_POOL;
static int nb_kit_layout_copy(uint8_t *dest, const uint8_t *src, int write) {
    uint32_t pos = 0;
    for (int i = 0; i < KIT_WINDOWS; i++) {
        uint32_t count = KIT_FIRST_GAP + 4096u * i - pos;
        nb_copy(dest, src, count);
        dest += count;
        src += count;
        for (int j = 0; j < KIT_GUARD; j++) {
            if (write)
                *dest++ = 0xff;
            else if (*src++ != 0xff)
                return 0;
        }
        pos += count + KIT_GUARD;
    }
    nb_copy(dest, src, KIT_PHYSICAL - pos);
    return 1;
}
static uint32_t nb_disk_len(int i) {
    return i == NB_SLOTS ? KIT_PHYSICAL : sizeof(NbProject);
}
// The platform selects the newest complete file *header*. Also check the
// contents. When a later bit error damages the most recent payload, keep
// the last good bank intact through the next save, including a power loss.
static int nb_stream_slot = -1;
static plat_file_t nb_stream;
static int nb_intact(int slot, const plat_file_t *file) {
    if (plat_file_size(file) != (int)nb_disk_len(slot))
        return 0;
    const void *src = plat_file_data(file);
    if (slot == NB_SLOTS)
        return src && nb_kit_layout_copy((uint8_t *)&kit_work.kit, src, 0) && nb_kit_valid(&kit_work.kit);
    return src && nb_valid(src);
}
// Pick both banks normally, or one bank by itself for recovery. In a
// single-bank view the platform reads or commits only that physical bank.
static int nb_source(int slot, plat_file_t *file, int writing) {
    const plat_file_t *pair = nb_files + slot;
    *file = *pair;
    const uint8_t *latest = plat_file_data(pair);
    if (!latest)
        return 0;
    if (nb_intact(slot, pair))
        return 1;
    plat_file_t single = *pair;
    single.b = single.a;
    int a_newest = plat_file_data(&single) == latest;
    single.a = single.b = a_newest ? pair->b : pair->a;
    if (!nb_intact(slot, &single))
        return 0;
    if (writing)
        single.a = single.b = a_newest ? pair->a : pair->b;
    *file = single;
    return 2;
}
// The first development builds saved a smaller bank inside the main
// data area. Read it once into the new in-memory layout. Leave both old
// copies untouched. Only a deliberate user upload writes a new bank.
static int nb_old_kit(NbKit *out) {
    const plat_file_t old = {0xd7000u, 0xda000u, 0x3000u};
    enum { N = 12098 };
    if (plat_file_size(nb_files + NB_SLOTS) >= 0 || plat_file_size(&old) != N)
        return 0;
    const uint8_t *raw = plat_file_data(&old);
    if (!raw || raw[0] != 'N' || raw[1] != 'B' || raw[2] != 'K' || raw[3] != '1')
        return 0;
    uint32_t c = nb_crc(raw + 8, N - 8);
    for (int i = 0; i < 4; i++)
        if (raw[i + 4] != (uint8_t)(c >> (i * 8)))
            return 0;
    nb_copy(out, raw, N);
    out->magic[3] = '2';
    for (int i = 0; i < 15; i++)
        if (nb_hit_end(out, i) > 24000)
            return 0;
    for (unsigned j = N; j < sizeof *out; j++)
        ((uint8_t *)out)[j] = 0x88;
    nb_copy(out->title, "USER  ", 6);
    nb_seal(out, sizeof *out);
    return nb_kit_valid(out);
}
static int nb_read(int slot, void *dst) {
    if (slot < 0 || slot > NB_SLOTS)
        return 0;
    plat_file_t file;
    int status = nb_source(slot, &file, 0);
    if (!status && slot == NB_SLOTS)
        return nb_old_kit(dst);
    if (status && slot == NB_SLOTS) {
        nb_copy(dst, &kit_work.kit, sizeof(NbKit));
        return status;
    }
    return status && !plat_file_read(&file, 0, dst, nb_file_len(slot)) ? status : 0;
}
static int nb_write(int slot, const void *buf, uint32_t len) {
    if (slot < 0 || slot > NB_SLOTS || len != nb_file_len(slot))
        return -1;
    plat_file_t target;
    nb_source(slot, &target, 1);
    const plat_file_t *file = &target;
    nb_stream_slot = -1;
    if (slot == NB_SLOTS) {
        if (!nb_kit_valid(buf) || !nb_kit_layout_copy(kit_work.wire, buf, 1))
            return -1;
        buf = kit_work.wire;
        len = KIT_PHYSICAL;
    }
    uint32_t crc = nb_crc(buf, len);
    if (plat_file_begin(file, len))
        return -1;
    for (uint32_t pos = 0; pos < len; pos += 512u) {
        uint32_t count = len - pos > 512u ? 512u : len - pos;
        if (plat_file_write(file, pos, (const uint8_t *)buf + pos, count))
            return -1;
        plat_yield();
    }
    return plat_file_commit(file, len, crc);
}
static int nb_prefs_valid(void) {
    NbPrefs *o = &prefs;
    return o->tag[0] == 'N' && o->tag[1] == 'B' && o->tag[2] == 'P' && o->tag[3] == 1 &&
           (o->slot < 4 || o->slot == 255) && o->step <= 16 && o->sync <= 3 && o->thru < 2 &&
           o->pressure < 2 && o->velocity < 3 && o->bright >= 4 && o->bright <= 16 && o->listen < 2 &&
           o->octave >= -3 && o->octave <= 4 && o->color < 3 && o->midi_track < 2 && o->autofollow < 2 &&
           o->multitrack < 2 && o->stem_pre < 2 && o->stem_trim <= 2 && o->usb_return <= 16;
}

// History deltas are relative to a snapshot of the current project. Swapping bytes
// makes undo and redo symmetric. A single large clean-up can undo a whole project.
#define NB_HISTORY 32
#define NB_DRAW_WAVE 0x7900000
#define NB_PICK_WAVE 0x7a00000
#define NB_DELTA 384
typedef struct {
    uint16_t n, off[NB_DELTA];
    uint8_t data[NB_DELTA];
} NbDelta;
static struct {
    NbProject shadow, big;
    NbDelta delta[NB_HISTORY];
    int head, count, cursor, saved;
    uint32_t when;
    int key;
} history PLAT_POOL;
static void nb_baseline(void) {
    history.head = history.count = history.cursor = 0;
    history.saved = ed.dirty ? -1 : 0;
    history.key = -1;
    nb_copy(&history.shadow, &songdata, sizeof songdata);
}
static void nb_changed(void) {
    ed.action = ed.need = 1;
    ed.edit_kind = -1;
}
static void nb_remember(void) {
    if (!ed.action)
        return;
    ed.action = 0;
    uint8_t *a = (uint8_t *)&songdata, *b = (uint8_t *)&history.shadow;
    int begin = 8, n = 0;
    while (begin < (int)sizeof songdata && a[begin] == b[begin])
        begin++;
    if (begin == (int)sizeof songdata)
        return;
    uint32_t now = plat_ms();
    if (history.cursor < history.count) {
        history.count = history.cursor;
        if (history.saved > history.cursor)
            history.saved = -1;
    }
    // One held SEQ gesture on Wave is one change, even if a key is
    // held to listen between strokes. Never merge across a save.
    int gesture = (ed.edit_kind == NB_DRAW_WAVE + ed.wave || ed.edit_kind == NB_PICK_WAVE + ed.ins) &&
                  (ed.buttons & NB_BIT(B_SEQ));
    int merge = ed.edit_kind >= 0 && history.key == ed.edit_kind && (gesture || now - history.when < 420u) &&
                history.cursor > 0 && history.cursor != history.saved;
    if (merge) {
        NbDelta *d = &history.delta[(history.head + history.cursor - 1) % NB_HISTORY];
        if (d->n == 65535)
            merge = 0;
        else {
            for (int j = 0; j < d->n; j++)
                b[d->off[j]] = d->data[j];
            history.cursor--;
            history.count--;
            begin = 8;
        }
    }
    if (history.count >= NB_HISTORY) {
        history.head = (history.head + 1) % NB_HISTORY;
        history.count--;
        history.cursor--;
        if (history.saved >= 0)
            history.saved--;
    }
    NbDelta *d = &history.delta[(history.head + history.cursor) % NB_HISTORY];
    for (int i = begin; i < (int)sizeof songdata; i++)
        if (a[i] != b[i]) {
            if (n >= NB_DELTA) {
                history.big = history.shadow;
                history.head = history.count = history.cursor = 0;
                history.saved = ed.dirty ? -1 : 0;
                d = &history.delta[0];
                n = 65535;
                break;
            }
            d->off[n] = i;
            d->data[n++] = b[i];
        }
    d->n = (uint16_t)n;
    if (n) {
        history.count++;
        history.cursor++;
    }
    // Returning to the starting value removes the edit. A new turn must
    // not consume the unrelated change underneath the removed one.
    history.key = n ? ed.edit_kind : -1;
    history.when = now;
    nb_copy(b, a, sizeof songdata);
    ed.dirty = history.cursor != history.saved;
    ed.generation++;
}
static void nb_history_move(int redo) {
    nb_remember();
    if (redo ? history.cursor >= history.count : !history.cursor) {
        nb_notice(redo ? "NO REDO" : "NO UNDO", "");
        return;
    }
    if (!redo)
        history.cursor--;
    NbDelta *d = &history.delta[(history.head + history.cursor) % NB_HISTORY];
    uint8_t *a = (uint8_t *)&songdata, *b = (uint8_t *)&history.big;
    int tempo = songdata.tempo;
    if (d->n == 65535) {
        app_panic();
        paused_dsp = 1;
        for (uint32_t j = 8; j < sizeof songdata; j++) {
            uint8_t t = a[j];
            a[j] = b[j];
            b[j] = t;
        }
        paused_dsp = 0;
    } else {
        uint32_t f = plat_lock();
        for (int i = 0; i < d->n; i++) {
            int k = d->off[i];
            uint8_t t = a[k];
            a[k] = d->data[i];
            d->data[i] = t;
        }
        plat_unlock(f);
    }
    if (redo)
        history.cursor++;
    history.key = -1;
    nb_copy(&history.shadow, &songdata, sizeof songdata);
    if (tempo != songdata.tempo)
        player.bpm = nb_bpm(songdata.tempo);
    ed.dirty = history.saved != history.cursor;
    ed.generation++;
    nb_notice(redo ? "REDO" : "UNDO", "");
}
static void nb_enter_project(int slot) {
    uint32_t keys = ed.keys, btn = ed.buttons;
    int user = ed.kit_ok, seq = ed.generation;
    nb_check_stop();
    nb_zero(&ed, sizeof ed);
    ed.kit_ok = user;
    ed.generation = seq + 1;
    ed.buttons = btn;
    ed.keys = keys;
    ed.transfer = ed.range = ed.anchor = -1;
    ed.clip_page = PAGE_CLIP_NONE;
    ed.slot = slot < 0 ? 0 : slot;
    ed.file = slot < 0 ? FILE_SAVE : FILE_LOAD;
    // Land on the first populated lane, including WAV-only projects.
    // The empty editor and normal four-channel songs still begin on PU1.
    for (int row = 0; row < 256; ++row) {
        int ch = 0;
        while (ch < 4 && songdata.song[row][ch] == NB_NONE)
            ch++;
        if (ch < 4) {
            ed.song = row;
            ed.channel = ch;
            break;
        }
    }
    ed.ins = songdata.instrument[ed.channel];
    ed.page = PG_PHRASE;
    ed.wave_pitch = 69;
    for (int c = 0; c < 4; c++) {
        ed.brush[c] = songdata.instrument[c];
        ed.last[c] = c == 3 ? 49 : 25;
    }
    ed.pot = (int)plat_master();
    nb_reset(&player, &songdata);
    player.stem_pre = prefs.stem_pre;
    player.stem_trim = prefs.stem_trim;
    player.sync = prefs.sync;
    player.midi_out = prefs.thru;
    player.user = user ? &userkit : 0;
    ed.ready = 1;
    nb_baseline();
    nb_force();
}
void app_init(void) {
    paused_dsp = 1;
    NbPrefs defaults = {{'N', 'B', 'P', 1}, 255, 1, 0, 0, 1, 0, 16, 1, 0, 0, 0, 0, 0, 1, 1, 16};
    prefs = defaults;
    int got = plat_store_load(OBJ_PREFS, &prefs, sizeof prefs);
    // Accept the earlier 16-byte preference block without losing its current slot.
    if (got == 16) {
        prefs.multitrack = 0;
        prefs.stem_pre = prefs.stem_trim = 1;
        prefs.usb_return = 16;
    }
    if ((got != (int)sizeof prefs && got != 16) || !nb_prefs_valid())
        prefs = defaults;
    plat_usb_audio_stereo(!prefs.multitrack);
    plat_usb_play_gain(prefs.usb_return * 256u);
    nb_stream_slot = -1;
    int kit = nb_read(NB_SLOTS, &userkit);
    ed.kit_ok = kit != 0;
    int loaded = prefs.slot < 4 ? nb_read(prefs.slot, &songdata) : 0;
    int failed = prefs.slot < 4 && !loaded;
    if (!loaded) {
        nb_init(&songdata, 1);
        prefs.slot = NB_NONE;
    }
    nb_enter_project(loaded ? prefs.slot : -1);
    if (failed)
        nb_notice("READ ERROR", "OPENED TEST");
    else if (loaded == 2 || kit == 2)
        nb_notice("RECOVERED", loaded == 2 ? "EARLIER SONG" : "EARLIER KIT");
    paused_dsp = 0;
}
static void nb_save(int slot) {
    if (player.playing) {
        nb_notice("STOP TO SAVE", "");
        return;
    }
    ed.transfer = -1;
    nb_remember();
    app_panic();
    paused_dsp = 1;
    nb_notice("SAVING", "...");
    nb_display();
    nb_seal(&songdata, sizeof songdata);
    int rc = nb_write(slot, &songdata, sizeof songdata);
    if (!rc) {
        prefs.slot = ed.slot = slot;
        history.saved = history.cursor;
        ed.dirty = 0;
        ed.file_dirty = 0;
        int pref = plat_store_save(OBJ_PREFS, &prefs, sizeof prefs);
        char name[2] = {(char)('A' + slot), 0};
        if (!pref)
            nb_notice("SAVED TO", name);
        else
            nb_notice("SAVED / PREFS FAILED", "");
        ed.generation++;
    } else
        nb_notice("SAVE FAILED", "CHECK FLASH");
    paused_dsp = 0;
}
static void nb_quick_save(void) {
    if (prefs.slot < 4) {
        nb_save(prefs.slot);
        return;
    }
    for (int i = 0; i < 4; i++)
        if (plat_file_size(&nb_files[i]) <= 0) {
            nb_save(i);
            return;
        }
    nb_page(PG_FILES);
    ed.file = FILE_SAVE;
    nb_notice("CHOOSE A SLOT", "");
}
static void nb_file_action(void) {
    if (player.playing) {
        nb_notice("STOP PLAYBACK", "");
        return;
    }
    int slot = ed.slot, action = ed.file;
    int filled = plat_file_size(&nb_files[slot]) > 0;
    if (action == FILE_LOAD && !filled) {
        nb_notice("EMPTY SLOT", "");
        return;
    }
    int warn = action == FILE_CLEAN || (action == FILE_SAVE ? filled : ed.dirty);
    if (warn && (!ed.confirm || (int32_t)(plat_ms() - ed.confirm_end) >= 0)) {
        ed.confirm = 1;
        ed.confirm_end = plat_ms() + 3000u;
        nb_notice(action == FILE_SAVE    ? "OVERWRITE?"
                  : action == FILE_CLEAN ? "CLEAN?"
                                         : "DISCARD?",
                  "SAVE AGAIN");
        ed.toast_end = ed.confirm_end;
        return;
    }
    // A local file operation takes ownership of the staging buffer.
    // A disconnected sender cannot resume an obsolete transfer into it.
    ed.confirm = 0;
    ed.transfer = -1;
    int loaded = 0;
    if (action == FILE_SAVE) {
        nb_save(slot);
        return;
    }
    if (action == FILE_CLEAN) {
        nb_clean(&songdata);
        nb_changed();
        nb_notice("MERGED DUPLICATES", "");
        return;
    }
    if (action == FILE_LOAD) {
        loaded = nb_read(slot, &incoming.song);
        if (!loaded) {
            nb_notice("DAMAGED FILE", "NOT LOADED");
            return;
        }
    }
    app_panic();
    paused_dsp = 1;
    if (action == FILE_LOAD) {
        songdata = incoming.song;
        prefs.slot = slot;
    } else {
        nb_init(&songdata, action == FILE_SWEEP   ? NB_PULSE_SWEEP
                           : action == FILE_WAVES ? NB_KEY_WAVES
                           : action == FILE_TEST  ? NB_BIT_TEST
                                                  : NB_BLANK);
        prefs.slot = NB_NONE;
    }
    nb_enter_project(action == FILE_LOAD ? slot : -1);
    paused_dsp = 0;
    if (loaded == 2)
        nb_notice("RECOVERED", "EARLIER SONG");
    else
        nb_notice(action == FILE_LOAD ? "LOADED" : action == FILE_NEW ? "NEW SONG" : file_names[action], "");
}

int app_file_busy(void) {
    return player.playing || check.running || paused_dsp || ed.keys != 0;
}
int app_file(uint32_t i, plat_file_info_t *info) {
    if (i > NB_SLOTS)
        return -1;
    int n = plat_file_size(&nb_files[i]);
    info->name = nb_filenames[i];
    info->kind = i == NB_SLOTS ? PLAT_FK_SAMPLE : PLAT_FK_PROJECT;
    info->flags = PLAT_FF_READ | PLAT_FF_WRITE;
    info->room = nb_file_len((int)i);
    info->size = n == (int)nb_disk_len((int)i) || (i == NB_SLOTS && ed.kit_ok) ? info->room : 0;
    return 0;
}
int app_file_read(uint32_t i, uint32_t off, uint8_t *dst, uint32_t n) {
    if (i > NB_SLOTS || paused_dsp)
        return -1;
    if (off == 0 || nb_stream_slot != (int)i) {
        nb_stream_slot = -1;
        if (!nb_source((int)i, &nb_stream, 0) && !(i == NB_SLOTS && nb_old_kit(&kit_work.kit)))
            return -1;
        nb_stream_slot = (int)i;
    }
    if (i == NB_SLOTS) {
        // nb_source decoded and verified the chosen bank. Invalidate the
        // read cache before every write because it shares the staging RAM.
        if (off > sizeof(NbKit) || n > sizeof(NbKit) - off)
            return -1;
        nb_copy(dst, (const uint8_t *)&kit_work.kit + off, n);
        return 0;
    }
    return plat_file_read(&nb_stream, off, dst, n);
}
int app_file_begin(uint32_t i, uint32_t size) {
    if (i > NB_SLOTS || size != nb_file_len((int)i) || app_file_busy())
        return -1;
    ed.transfer = (int)i;
    ed.transfer_pos = 0;
    ed.transfer_end = (int)size;
    return 0;
}
int app_file_write(uint32_t i, uint32_t off, const uint8_t *src, uint32_t n) {
    if (i > NB_SLOTS || ed.transfer != (int)i || off != (uint32_t)ed.transfer_pos || off > sizeof incoming ||
        n > sizeof incoming - off || off + n > (uint32_t)ed.transfer_end)
        return -1;
    nb_copy(incoming.bytes + off, src, n);
    ed.transfer_pos += (int)n;
    return 0;
}
int app_file_commit(uint32_t i, uint32_t size, uint32_t crc) {
    if (i > NB_SLOTS || ed.transfer != (int)i || app_file_busy() || size != nb_file_len((int)i) ||
        ed.transfer_pos != (int)size || crc != nb_crc(incoming.bytes, size))
        return -1;
    ed.transfer = -1;
    if (i == NB_SLOTS ? !nb_kit_valid(&incoming.kit) : !nb_valid(&incoming.song))
        return -1;
    app_panic();
    paused_dsp = 1;
    int rc = nb_write((int)i, &incoming, size);
    if (!rc) {
        if (i == NB_SLOTS) {
            userkit = incoming.kit;
            ed.kit_ok = 1;
            player.user = &userkit;
        } else if (i == prefs.slot) {
            prefs.slot = NB_NONE;
            ed.dirty = 1;
            history.saved = -1;
        }
        ed.generation++;
        nb_notice("USB RECEIVED", nb_filenames[i]);
    }
    paused_dsp = 0;
    return rc;
}
int app_file_delete(uint32_t i) {
    (void)i;
    return -1;
}
