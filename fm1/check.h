// SPDX-License-Identifier: MPL-2.0
// Match the seven steady signals in gameboy/chip.asm. Keep the test project
// and playback state independent of the user's song, undo and USB buffers.
enum { CHECK_COUNT = 7, CHECK_ON = 53161, CHECK_STEP = 70882 };
typedef struct {
    uint8_t channel, note, duty;
    const char *name, *label;
} NbReading;
static const NbReading readings[CHECK_COUNT] = {
    {PU1, 34, 2, "SQUARE", "50%"},     {PU1, 34, 0, "NARROW", "12.5%"}, {PU2, 34, 1, "PULSE", "25%"},
    {WAV, 34, 2, "TRIANGLE", "4 BIT"}, {NOI, 55, 2, "LONG", "15 BIT"},  {NOI, 115, 2, "SHORT", "7 BIT"},
    {NOI, 60, 2, "FAST", "NR43 00"},
};
static NbProject check_patch PLAT_POOL;
static NbEngine check_synth PLAT_POOL;
static struct {
    volatile int running, id, all;
    volatile uint32_t age;
    int color, amp;
} check;

static void nb_check_stop(void) {
    uint32_t lock = plat_lock();
    check.running = 0;
    check.age = 0;
    plat_unlock(lock);
}
static void nb_check_enter(void) {
    nb_check_stop();
    // These RAM pools are not assumed to be clear on a warm boot.
    nb_init(&check_patch, 0);
    for (int i = 0; i < 32; i++)
        nb_pack(check_patch.wave[0], i, i < 16 ? i : 31 - i);
    for (int i = 0; i < 4; i++) {
        NbInst *v = &check_patch.inst[i];
        v->env[0] = 0xf0;
        v->safe = 0;
        v->pitch = 0;
    }
    check_patch.chain[0][0].phrase = 0;
    check.id = ed.pos[PG_CHECK];
}
static void nb_check_play(int id, int all) {
    uint32_t lock = plat_lock();
    check.id = all ? 0 : nb_limit(id, 0, CHECK_COUNT - 1);
    ed.pos[PG_CHECK] = check.id;
    check.age = 0;
    check.all = all;
    check.running = 1;
    plat_unlock(lock);
    ed.need = 1;
    ed.toast_end = 0;
}
static void nb_check_next(uint32_t master) {
    const NbReading *r = readings + check.id;
    NbProject *p = &check_patch;
    for (int i = 0; i < 4; i++)
        p->song[0][i] = i == r->channel ? 0 : NB_NONE;
    p->inst[r->channel].duty = r->duty;
    p->phrase[0][0] = (NbCell){r->note, r->channel, 0, 0};
    p->timing = check.color ? TIMER_CGB : TIMER_DMG;
    p->amp = check.amp;
    nb_reset(&check_synth, p);
    check_synth.stem_pre = prefs.stem_pre;
    check_synth.stem_trim = prefs.stem_trim;
    // Seed the smoothing filter at the current knob gain, including zero.
    // A fresh test must never start out louder than the master setting.
    check_synth.gain = (float)master / 4096.0f;
    nb_start(&check_synth, p, MODE_SONG, r->channel, 0, 0, 0);
}
// Each 72-frame tone and 24-frame gap has a fixed position in the audio
// stream. Rounding their combined length to 70882 samples leaves the final
// onset within one sample of the ideal 4,194,304 Hz reference clock.
static void nb_check_render(int32_t *lr, uint32_t n, uint32_t master, int16_t *stems) {
    while (n) {
        uint32_t age = check.age;
        int active = check.running && age < CHECK_ON;
        uint32_t count = check.running ? (active ? CHECK_ON : CHECK_STEP) - age : n;
        if (count > n)
            count = n;
        if (active) {
            if (!age)
                nb_check_next(master);
            nb_render_stems(&check_synth, &check_patch, lr, count, master, stems);
        } else {
            nb_zero(lr, count * 2 * sizeof *lr);
            if (stems)
                nb_zero(stems, count * 4 * sizeof *stems);
        }
        n -= count;
        lr += count * 2;
        if (stems)
            stems += count * 4;
        if (!check.running)
            break;
        age += count;
        if (age == CHECK_ON && (!check.all || check.id == CHECK_COUNT - 1)) {
            check.running = 0;
            age = 0;
        } else if (age == CHECK_STEP) {
            check.id++;
            age = 0;
        }
        check.age = age;
    }
}
