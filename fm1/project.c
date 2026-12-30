// SPDX-License-Identifier: MPL-2.0
#include "nibble.h"

const char *const nb_commands = "-ABCDEFGHKLMOPRSTVWZ";
const char *const nb_fx_name[FX_COUNT] = {"NO COMMAND",    "TABLE",        "CHANCE",  "CHORD", "DELAY",
                                          "ENVELOPE",      "FINE / FRAME", "GROOVE",  "HOP",   "KILL",
                                          "SLIDE",         "MASTER",       "OUTPUT",  "PITCH", "RETRIG",
                                          "SWEEP / SHAPE", "TEMPO",        "VIBRATO", "WAVE",  "RANDOMIZE"};
const char *const nb_kits[NB_KITS] = {"BITS", "DUST", "TINS", "USER"};
// Instrument 40, in cartridge order. Code zero is the end marker.
const char *const nb_phones[NB_PHONES] = {
    "---", "AA-", "AE-", "AO-", "AR-", "AW-", "AX-", "AY-", "BB1", "BB2", "CH-", "DD1", "DD2", "DH1", "DH2",
    "EH-", "EL-", "ER1", "ER2", "EY-", "FF-", "GG1", "GG2", "GG3", "HH1", "HH2", "IH-", "IY-", "JH-", "KK1",
    "KK2", "KK3", "LL-", "MM-", "NG-", "NN1", "NN2", "OR-", "OW-", "OY-", "PP-", "RR1", "RR2", "SH-", "SS-",
    "TH-", "TT1", "TT2", "UH-", "UW1", "UW2", "VV-", "WH-", "WW-", "XR-", "YR-", "YY1", "YY2", "ZH-", "ZZ-"};
// The long noise scale is zero-based hexadecimal. The short scale
// names the repeating 127-step pattern. On the lowest octaves the sign
// occupies the middle column normally used by the sharp sign.
void nb_note_label(char buf[4], int n, int type) {
    static const char digits[] = "0123456789ABCDEF";
    int octave;
    if (type == NOISE) {
        int pos = nb_limit(n, 1, 120) - 1;
        if (pos < 60) {
            buf[0] = digits[pos >> 4];
            buf[1] = digits[pos & 15];
            buf[2] = 0;
            return;
        }
        pos -= 60;
        octave = pos < 57 ? (pos + 1) / 4 - 9 : pos - 51;
        buf[0] = pos < 56 ? "DFGC"[pos & 3] : pos == 56 ? 'F' : 'C';
        buf[1] = octave < 0 ? '-' : buf[0] == 'G' ? '#' : ' ';
        if (octave < 0)
            octave = -octave;
    } else {
        int midi = nb_sound_note(n, type == WAVE ? WAVE : PULSE);
        buf[0] = "CCDDEFFGGAAB"[midi % 12];
        buf[1] = (0x54a & (1 << (midi % 12))) ? '#' : ' ';
        octave = midi / 12 - 1;
    }
    buf[2] = digits[octave & 15];
    buf[3] = 0;
}
void nb_zero(void *p, uint32_t n) {
    uint8_t *s = p;
    while (n--)
        *s++ = 0;
}
void nb_copy(void *to, const void *from, uint32_t n) {
    uint8_t *a = to;
    const uint8_t *b = from;
    while (n--)
        *a++ = *b++;
}
static int same(const void *a, const void *b, uint32_t n) {
    const uint8_t *x = a, *y = b;
    while (n--)
        if (*x++ != *y++)
            return 0;
    return 1;
}
uint32_t nb_crc(const void *p, uint32_t n) {
    const uint8_t *s = p;
    uint32_t c = ~0u;
    while (n--) {
        c ^= *s++;
        for (int i = 0; i < 8; i++)
            c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1u)));
    }
    return ~c;
}
void nb_seal(void *p, uint32_t n) {
    uint8_t *a = p;
    uint32_t c = nb_crc(a + 8, n - 8);
    for (int i = 0; i < 4; i++)
        a[4 + i] = (uint8_t)(c >> (8 * i));
}
static int valid_crc(const void *p, uint32_t n) {
    const uint8_t *a = p;
    uint32_t c = nb_crc(a + 8, n - 8);
    for (int i = 0; i < 4; i++)
        if (a[4 + i] != (uint8_t)(c >> (8 * i)))
            return 0;
    return 1;
}
static int label(const char *s, int n) {
    for (int i = 0; i < n; i++)
        if (s[i] && (s[i] < 32 || s[i] > 126))
            return 0;
    return 1;
}
int nb_kit_valid(const NbKit *k) {
    if (!k || !same(k, "NBK2", 4) || !valid_crc(k, sizeof *k) || !label(k->title, 6))
        return 0;
    for (int i = 0; i < 15; i++) {
        if (!label(k->name[i], 4) || nb_hit_end(k, i) < nb_hit_end(k, i - 1) ||
            nb_hit_end(k, i) > 2 * NB_KIT_BYTES)
            return 0;
    }
    return 1;
}
int nb_valid(const NbProject *p) {
    if (!p || !same(p, "NIB1", 4) || !valid_crc(p, sizeof *p) || !label(p->title, 8) ||
        p->groove >= NB_GROOVES || p->deep > 1 || p->timing > TIMER_CGB || p->amp >= NB_AMPS)
        return 0;
    for (int ch = 0; ch < 4; ch++) {
        if (p->gain[ch] > 15 || p->pan[ch] > 3 || p->instrument[ch] > NB_SPEECH)
            return 0;
        for (int i = 0; i < 256; i++)
            if (p->song[i][ch] != NB_NONE && p->song[i][ch] >= NB_CHAINS)
                return 0;
    }
    for (int i = 0; i < NB_INST; i++) {
        const NbInst *v = &p->inst[i];
        const NbSlice *s = &p->slice[i];
        if (v->type > NOISE || v->duty > 3 || v->pan > 3 || v->level > 3 || v->pitch > 3 || v->vibrato > 5 ||
            v->rate > 15 || v->speed == 0 || v->play > 3 || v->frames > 15 || v->loop > 15 ||
            v->length > 64 || v->sweep > 127 || v->step > 1 || v->clip > 3 || v->half > 1 || v->safe > 1 ||
            v->transpose > 1 || (v->table != NB_NONE && v->table >= 32) || v->kit[0] >= NB_KITS ||
            v->kit[1] >= NB_KITS || s->cart_kit[0] > 64 || s->cart_kit[1] > 64 || s->loop[0] > 2 ||
            s->loop[1] > 2 || !label(v->name, 5))
            return 0;
    }
    for (int i = 0; i < NB_WORDS; i++) {
        if (!label(p->word[i].name, 4))
            return 0;
        for (int j = 0; j < 16; j++)
            if (p->word[i].phone[j] >= NB_PHONES)
                return 0;
    }
    for (int i = 0; i < 16; i++) {
        const NbSynth *s = &p->synth[i];
        if (s->signal > 3 || s->filter > 3 || s->dist > 2 || s->phase > 3)
            return 0;
    }
    for (int i = 0; i < 32; i++) {
        if (!p->grooves[i][0])
            return 0;
        for (int j = 0; j < 16; j++) {
            const NbTableCell *t = &p->table[i][j];
            if (t->fx >= FX_COUNT || t->fx2 >= FX_COUNT)
                return 0;
        }
    }
    for (int i = 0; i < 255; i++)
        for (int j = 0; j < 16; j++) {
            const NbCell *c = &p->phrase[i][j];
            if ((c->ins != NB_NONE && c->ins > NB_SPEECH) || c->fx >= FX_COUNT)
                return 0;
        }
    return 1;
}

static void textfield(char *dest, const char *src, int n) {
    for (int i = 0; i < n; i++)
        dest[i] = *src ? *src++ : ' ';
}
void nb_preset(NbInst *v, int type) {
    static const char *const label[] = {"PULSE", "GLASS", "BITS", "HISS"};
    nb_zero(v, sizeof *v);
    textfield(v->name, label[type], 5);
    v->type = type;
    v->vibrato = 1;
    v->duty = 0;
    v->pan = 3;
    v->pitch = FAST;
    v->transpose = type < 2;
    v->env[0] = 0x88;
    v->env[1] = 0;
    v->level = 3;
    v->sweep = 0x7f;
    v->table = NB_NONE;
    v->speed = 4;
    v->frames = 15;
    v->kit[1] = 1;
    v->safe = 1;
}

// Crossfade two adjacent partials against a fixed base wave. The CUTOFF
// field is a harmonic index plus four fractional bits. For the two odd
// series each partial spans twice as much of the knob's range.
static void harmonic_wave(int *wave, const NbSynth *s, const int *a) {
    int series = s->signal == 1 ? 0 : s->signal == 0 ? 1 : 2;
    int cut = series ? a[1] >> 1 : a[1];
    int h = cut >> 4, t = cut & 15, q = nb_limit(a[2], s->filter == 2, 15);
    int start = series ? 8 + 8 * series : 0;
    const int8_t *base = 0;
    if (s->filter == 0)
        base = bank_low + 32 * (start + h);
    else if (s->filter == 1)
        base = bank_high + 32 * (start + h);
    else if (s->filter == 3) {
        // All-pass joins the second half of a period to the first
        // half of the next brighter one.
        base = bank_low + 32 * (start + (series ? 3 : 7)) + 16;
    }
    const int8_t *partial = bank_part + 32 * (start + series + h);
    int a0 = (15 - t) * (q + (s->filter == 1));
    int a1 = t * (q + (s->filter == 0));
    for (int j = 0; j < 32; j++) {
        int fixed = base ? base[j] : 0;
        wave[j] = fixed + ((partial[j] * a0) >> 4) + ((partial[32 + j] * a1) >> 4);
    }
}
// Forward resampling rather than interpolating backwards through an ideal
// waveform. Each input contributes to two adjacent output cells. This gives
// the measured triangular low-pass response, including the wrap at tap 0.
static void compress_wave(int *wave, int mode, int phase) {
    if (!phase)
        return;
    int width = 256 - phase;
    int sum[32] = {0}, weight[32] = {0};
    if (mode == 3) {
        for (int i = 0; i < 32; i++) {
            int index = 1 + ((i ? i : 32) * 32 - 16) / (32 - (phase >> 3));
            sum[i] = wave[index & 31];
        }
        nb_copy(wave, sum, sizeof sum);
        return;
    }
    int count = 32, total = 32;
    if (mode == 2) {
        // In SYNC the period repeats. Average pairs before compressing
        // when more than two source taps fit in a destination tap.
        while (count * 4 > width) {
            count >>= 1;
            for (int i = 0; i < count; i++)
                wave[i] = (uint8_t)(wave[2 * i] + wave[2 * i + 1]) >> 1;
        }
        total = (256 * count + width - 1) / width;
    }
    int step = phase + (phase >> 5);
    for (int k = 0; k < total; k++) {
        int position, value;
        if (mode == 2) {
            int j = (k + 1) & (count - 1);
            // The first and seam samples use the preceding reduction level.
            value = wave[j + (count < 32 && (!j || !k) ? count : 0)];
            position = 256 + k * width * (32 / count);
        } else {
            // PINCH compresses the full cycle into the first part of the
            // bank. WARP reverses the direction of the offset halfway.
            position = (k + 1) * 256 - (mode ? nb_min(k, 30 - k) : k) * step;
            value = wave[(k + 1) & 31];
        }
        int a = (position >> 8) & 31, b = (a + 1) & 31, w = position & 255;
        sum[a] += value * (256 - w);
        weight[a] += 256 - w;
        sum[b] += value * w;
        weight[b] += w;
    }
    for (int i = 0; i < 32; i++) {
        if (!mode && weight[i] < 256) {
            sum[i] += 8 * (256 - weight[i]);
            weight[i] = 256;
        }
        wave[i] = weight[i] ? (uint16_t)sum[i] / weight[i] : 8;
    }
}
static int distort(int value, int mode, int limit) {
    // LIMIT counts the intervals between permitted DAC levels. Distort
    // the quantized result, including the asymmetry of even limits.
    if (!limit)
        return 7;
    int low = 7 - (limit >> 1), relative = ((127 - value) >> 4) - low;
    if (mode == 0)
        relative = nb_limit(relative, 0, limit);
    else if (mode == 1) {
        int folded = nb_wrap(relative, 2 * limit);
        relative = folded <= limit ? folded : 2 * limit - folded;
    } else
        relative = nb_wrap(relative, limit + 1);
    return low + relative;
}
// Interpolate from the smaller endpoint using an inclusive range.
// A large sweep will stop a few steps short of the upper bound.
static int morph(int a, int b, int index) {
    if (b < a)
        return b + ((nb_min(255, a - b + 1) * (15 - index)) >> 4);
    return a + ((nb_min(255, b - a + 1) * index) >> 4);
}
void nb_generate(NbProject *p, int bank) {
    NbSynth *s = &p->synth[bank];
    for (int f = 0; f < 16; f++) {
        int a[6], raw[32];
        for (int i = 0; i < 5; i++)
            a[i] = morph(s->start[i], s->end[i], f);
        a[5] = morph((s->start[5] & 31) * 8, (s->end[5] & 31) * 8, f);
        int custom = s->signal == 3;
        if (custom) {
            for (int i = 0; i < 32; i++)
                raw[i] = 15 - nb_packed(p->wave[240 + bank], i);
        } else
            harmonic_wave(raw, s, a);
        for (int i = 0; i < 32; i++) {
            int level = custom ? (2 * raw[i] - 15) * 8 : raw[i];
            int value = ((int16_t)(level * a[0]) >> 4) + a[3];
            raw[i] = (uint8_t)(15 - distort(value, s->dist, a[4]));
        }
        // Phase mixing acts on the quantized DAC data, after distortion.
        compress_wave(raw, s->phase, a[5]);
        // LIMIT above 0F allows the lower nibble to carry into its partner.
        for (int i = 0; i < 32; i += 2)
            p->wave[bank * 16 + f][i >> 1] = (uint8_t)(255 - 16 * raw[i] - raw[i + 1]);
    }
}

// Allocation considers both references and content. Unlinked objects can be re-used from
// the browser until CLEAN, and an unused but hand-edited instrument must never be overwritten.
static void allocated(const NbProject *p, int kind, uint8_t *used) {
    if (kind == OBJ_CHAIN) {
        for (int r = 0; r < 256; r++)
            for (int ch = 0; ch < 4; ch++)
                used[p->song[r][ch]] = 1;
        for (int c = 0; c < 128; c++)
            for (int j = 0; j < 16; j++)
                if (p->chain[c][j].phrase != NB_NONE)
                    used[c] = 1;
    } else if (kind == OBJ_PHRASE) {
        for (int c = 0; c < 128; c++)
            for (int j = 0; j < 16; j++)
                used[p->chain[c][j].phrase] = 1;
        for (int f = 0; f < 255; f++)
            for (int j = 0; j < 16; j++) {
                const NbCell *a = &p->phrase[f][j];
                if (a->note || a->ins != NB_NONE || a->fx || a->arg)
                    used[f] = 1;
            }
    } else if (kind == OBJ_INST) {
        NbInst empty;
        nb_preset(&empty, PULSE);
        for (int i = 0; i < 64; i++)
            if (!same(&p->inst[i], &empty, sizeof empty))
                used[i] = 1;
        for (int ch = 0; ch < 4; ch++)
            used[p->instrument[ch]] = 1;
        for (int i = 0; i < 255; i++)
            for (int j = 0; j < 16; j++)
                used[p->phrase[i][j].ins] = 1;
    } else if (kind == OBJ_TABLE) {
        NbTableCell empty = {0};
        for (int i = 0; i < 64; i++)
            used[p->inst[i].table] = 1;
        for (int i = 0; i < 255; i++)
            for (int j = 0; j < 16; j++)
                if (p->phrase[i][j].fx == FX_A)
                    used[p->phrase[i][j].arg] = 1;
        for (int t = 0; t < 32; t++)
            for (int j = 0; j < 16; j++) {
                const NbTableCell *r = &p->table[t][j];
                if (!same(r, &empty, sizeof empty))
                    used[t] = 1;
                if (r->fx == FX_A)
                    used[r->arg] = 1;
                if (r->fx2 == FX_A)
                    used[r->arg2] = 1;
            }
    } else {
        for (int i = 0; i < 64; i++)
            if (p->inst[i].type == WAVE)
                used[p->inst[i].frame >> 4] = 1;
        for (int i = 0; i < 16; i++) {
            if (p->edited[i])
                used[i] = 1;
            if (p->synth[i].signal == 3)
                used[15] = 1;
        }
    }
}
static int take_free(uint8_t *used, int n) {
    for (int i = 0; i < n; i++)
        if (!used[i]) {
            used[i] = 1;
            return i;
        }
    return -1;
}
int nb_free(const NbProject *p, int kind, uint8_t *taken) {
    static const int limits[] = {128, 255, 64, 32, 16};
    uint8_t mask[256] = {0};
    if (taken)
        nb_copy(mask, taken, 256);
    allocated(p, kind, mask);
    return take_free(mask, limits[kind]);
}
int nb_used(const NbProject *p, int kind, int index) {
    uint8_t bits[256] = {0};
    allocated(p, kind, bits);
    return bits[index];
}
// Allocate an entire graph before changing any reference. Repeats of a phrase in a
// deep clone point to one new phrase, keeping the intentional repeats linked.
int nb_clone(NbProject *p, int kind, int source, int deep) {
    uint8_t taken[256] = {0};
    taken[source] = 1;
    int id = nb_free(p, kind, taken);
    if (id < 0)
        return -1;
    if (kind == OBJ_CHAIN) {
        NbLink newlinks[16];
        nb_copy(newlinks, p->chain[source], sizeof newlinks);
        if (deep) {
            int map[16], count = 0;
            uint8_t used[256] = {0};
            allocated(p, OBJ_PHRASE, used);
            for (int j = 0; j < 16; j++) {
                int old = newlinks[j].phrase;
                if (old == NB_NONE)
                    continue;
                int k;
                for (k = 0; k < count; k++)
                    if ((map[k] >> 8) == old)
                        break;
                if (k == count) {
                    int copy = take_free(used, 255);
                    if (copy < 0)
                        return -1;
                    map[count++] = (old << 8) | copy;
                }
                newlinks[j].phrase = map[k] & 255;
            }
            for (int i = 0; i < count; i++)
                nb_copy(p->phrase[map[i] & 255], p->phrase[map[i] >> 8], sizeof p->phrase[0]);
        }
        nb_copy(p->chain[id], newlinks, sizeof newlinks);
    } else if (kind == OBJ_PHRASE)
        nb_copy(p->phrase[id], p->phrase[source], sizeof p->phrase[0]);
    else if (kind == OBJ_INST) {
        p->inst[id] = p->inst[source];
        p->slice[id] = p->slice[source];
    } else if (kind == OBJ_TABLE)
        nb_copy(p->table[id], p->table[source], sizeof p->table[0]);
    else {
        p->synth[id] = p->synth[source];
        for (int j = 0; j < 16; j++)
            nb_copy(p->wave[id * 16 + j], p->wave[source * 16 + j], 16);
        p->edited[id] = 1;
    }
    return id;
}
int nb_ensure(NbProject *p, int row, int ch, int link, int phrase) {
    int c = p->song[row][ch];
    if (c == NB_NONE)
        c = nb_free(p, OBJ_CHAIN, 0);
    if (c < 0)
        return -1;
    if (!phrase) {
        p->song[row][ch] = c;
        return c;
    }
    int f = p->chain[c][link].phrase;
    if (f == NB_NONE)
        f = nb_free(p, OBJ_PHRASE, 0);
    if (f < 0)
        return -1;
    p->song[row][ch] = c;
    p->chain[c][link].phrase = f;
    return f;
}
int nb_clean(NbProject *p) {
    uint8_t chains[256] = {0}, phrases[256] = {0};
    int freed = 0;
    for (int i = 0; i < 256; i++)
        for (int ch = 0; ch < 4; ch++)
            chains[p->song[i][ch]] = 1;
    for (int i = 0; i < 128; i++)
        if (chains[i])
            for (int j = 0; j < 16; j++)
                phrases[p->chain[i][j].phrase] = 1;
    for (int i = 0; i < 255; i++) {
        if (phrases[i]) {
            for (int j = 0; j < i; j++)
                if (phrases[j] && same(p->phrase[i], p->phrase[j], sizeof p->phrase[0])) {
                    for (int c = 0; c < 128; c++)
                        for (int k = 0; k < 16; k++)
                            if (p->chain[c][k].phrase == i)
                                p->chain[c][k].phrase = j;
                    phrases[i] = 0;
                    break;
                }
        }
        if (!phrases[i]) {
            for (int j = 0; j < 16; j++) {
                NbCell *r = &p->phrase[i][j];
                if (r->note || r->ins != NB_NONE || r->fx || r->arg)
                    freed++;
                *r = (NbCell){0, NB_NONE, 0, 0};
            }
        }
    }
    for (int i = 0; i < 128; i++) {
        if (chains[i]) {
            for (int j = 0; j < i; j++)
                if (chains[j] && same(p->chain[i], p->chain[j], sizeof p->chain[0])) {
                    for (int r = 0; r < 256; r++)
                        for (int ch = 0; ch < 4; ch++)
                            if (p->song[r][ch] == i)
                                p->song[r][ch] = j;
                    chains[i] = 0;
                    break;
                }
        }
        if (!chains[i])
            for (int j = 0; j < 16; j++)
                p->chain[i][j] = (NbLink){NB_NONE, 0};
    }
    return freed;
}

static void init_tones(NbProject *p) {
    for (int i = 0; i < 64; i++)
        nb_preset(&p->inst[i], PULSE);
    NbInst *v = p->inst;
    textfield(v[0].name, "PLUCK", 5);
    v[0].env[0] = 0xc2;
    v[0].env[1] = 0x72;
    v[0].duty = 1;
    textfield(v[1].name, "PRISM", 5);
    v[1].duty = 0;
    v[1].env[0] = 0x74;
    v[1].fine = 16;
    nb_preset(v + 2, WAVE);
    v[2].play = PINGPONG;
    v[2].speed = 2;
    textfield(v[2].name, "REED", 5);
    nb_preset(v + 3, NOISE);
    v[3].env[0] = 0x81;
    v[3].length = 12;
    nb_preset(v + 4, KIT);
    nb_preset(v + 5, NOISE);
    v[5].env[0] = 0xc2;
    textfield(v[5].name, "SNARE", 5);
    nb_preset(v + 6, PULSE);
    v[6].sweep = 0x25;
    v[6].env[0] = 0xe1;
    v[6].transpose = 0;
    textfield(v[6].name, "THUMP", 5);
    nb_preset(v + 7, WAVE);
    v[7].frame = 16;
    v[7].play = LOOP;
    textfield(v[7].name, "SAW", 5);
    v[8] = v[0];
    v[8].table = 0;
    textfield(v[8].name, "PINGS", 5);
    v[9] = v[1];
    v[9].pitch = TICK;
    v[9].table = 1;
    textfield(v[9].name, "STACK", 5);
    nb_preset(v + 10, NOISE);
    v[10].env[0] = 0xb2;
    textfield(v[10].name, "METAL", 5);
    v[11] = v[4];
    v[11].kit[0] = 3;
    textfield(v[11].name, "USER", 5);
    // Sixteen editable banks on the white keys. Each row contains the
    // oscillator, filter, distortion and phase mode, then two endpoints
    // for volume, cutoff, resonance, bias, DAC limit and phase amount.
    static const NbSynth voices[16] = {
        {2, 0, 0, 1, {21, 184, 1, 0, 15, 0}, {19, 42, 2, 0, 15, 12}},
        {1, 0, 0, 0, {16, 255, 0, 0, 15, 0}, {16, 30, 0, 0, 15, 0}},
        {0, 0, 0, 1, {14, 249, 1, 0, 15, 1}, {18, 32, 0, 0, 15, 14}},
        {1, 0, 0, 0, {16, 17, 0, 0, 15, 0}, {18, 204, 4, 0, 15, 7}},
        {1, 2, 0, 0, {25, 54, 3, 0, 15, 8}, {19, 94, 7, 0, 15, 0}},
        {2, 0, 1, 2, {25, 178, 3, 0, 15, 6}, {28, 60, 5, 0, 15, 11}},
        {1, 0, 0, 2, {16, 240, 1, 0, 15, 16}, {22, 59, 4, 0, 15, 4}},
        {0, 0, 1, 0, {20, 98, 5, 0, 15, 3}, {21, 148, 7, 0, 13, 17}},
        {0, 1, 0, 0, {24, 72, 3, 0, 15, 0}, {37, 158, 5, 0, 15, 4}},
        {1, 0, 1, 1, {39, 139, 2, 0, 15, 4}, {18, 239, 1, 0, 15, 15}},
        {1, 2, 2, 3, {28, 88, 6, 0, 15, 1}, {31, 123, 8, 0, 15, 6}},
        {2, 0, 0, 0, {16, 220, 2, 0, 15, 19}, {19, 162, 1, 0, 15, 1}},
        {0, 0, 0, 3, {14, 69, 1, 0, 10, 0}, {20, 178, 3, 0, 7, 7}},
        {0, 3, 1, 2, {15, 90, 2, 0, 15, 9}, {25, 211, 3, 0, 15, 1}},
        {1, 0, 2, 1, {32, 163, 1, 0, 15, 2}, {44, 110, 6, 0, 15, 11}},
        {2, 0, 0, 3, {16, 158, 4, 0, 15, 6}, {24, 53, 2, 0, 15, 26}},
    };
    for (int i = 0; i < 16; i++) {
        p->synth[i] = voices[i];
        nb_generate(p, i);
    }
    for (int i = 0; i < NB_WORDS; i++) {
        textfield(p->word[i].name, "W-0", 4);
        p->word[i].name[2] = "0123456789ABCD"[i];
    }
    p->word[0] = (NbWord){{'B', 'I', 'T', ' '}, {9, 26, 47}, {4, 6, 4}};
    p->word[1] = (NbWord){{'G', 'O', ' ', ' '}, {23, 38}, {4, 10}};
    for (int i = 0; i < 4; i++) {
        p->table[0][i].env = (uint8_t)((12 - i * 3) * 16 + 2);
        p->table[0][i].transpose = (int8_t)((i & 1) * 12);
    }
    p->table[0][4].fx = FX_K;
    p->table[1][1].transpose = 3;
    p->table[1][2].transpose = 7;
    p->table[1][3].fx = FX_H;
}
void nb_init(NbProject *p, int example) {
    int demo = example == NB_BIT_TEST;
    nb_zero(p, sizeof *p);
    nb_copy(p->magic, "NIB1", 4);
    textfield(p->title, demo ? "BIT TEST" : "UNTITLED", 8);
    p->tempo = demo ? 125 : 128;
    p->deep = 1;
    p->timing = TIMER_DMG;
    for (int i = 0; i < 4; i++) {
        p->instrument[i] = i;
        p->gain[i] = 15;
        p->pan[i] = 3;
    }
    for (int r = 0; r < 256; r++)
        for (int ch = 0; ch < 4; ch++)
            p->song[r][ch] = NB_NONE;
    for (int i = 0; i < 128; i++)
        for (int j = 0; j < 16; j++)
            p->chain[i][j].phrase = NB_NONE;
    for (int i = 0; i < 255; i++)
        for (int j = 0; j < 16; j++)
            p->phrase[i][j].ins = NB_NONE;
    for (int g = 0; g < 32; g++) {
        p->grooves[g][0] = 6;
        p->grooves[g][1] = 6;
    }
    p->grooves[1][0] = 7;
    p->grooves[1][1] = 5;
    p->grooves[2][0] = 8;
    p->grooves[2][1] = 4;
    p->grooves[3][0] = p->grooves[3][1] = 4;
    init_tones(p);
    if (!demo) {
        for (int ch = 0; ch < 4; ch++)
            nb_preset(&p->inst[ch], nb_voice_type(ch));
        p->inst[3].safe = 0;
        p->inst[3].transpose = 1;
        // Fresh projects open on the plain saw. Pinch the subsequent
        // frames so manual selection is useful before any synth edits.
        p->synth[0] = (NbSynth){1, 0, 0, 0, {16, 255, 0, 0, 15, 0}, {16, 255, 0, 0, 15, 22}};
        nb_generate(p, 0);
    }
    if (example == NB_PULSE_SWEEP) {
        // One C, four register settings. Set an audible rising sweep,
        // reverse it twice on the held note, then return to steady C.
        textfield(p->title, "PU1SWEEP", 8);
        p->song[0][PU1] = 0;
        p->chain[0][0] = (NbLink){0, 0};
        p->inst[0].duty = 2;
        p->inst[0].env[0] = 0xf0;
        p->inst[0].sweep = 0x3c ^ 127;
        p->phrase[0][0] = (NbCell){25, 0, FX_S, 0x15};
        p->phrase[0][4] = (NbCell){0, NB_NONE, FX_S, 8};
        p->phrase[0][8] = (NbCell){0, NB_NONE, FX_S, 8};
        p->phrase[0][12] = (NbCell){0, NB_NONE, FX_S, 0x27};
    }
    if (example == NB_KEY_WAVES) {
        // Exactly reproducible with the keyboard. No slot is consumed.
        textfield(p->title, "KEYWAVES", 8);
        p->song[0][WAV] = 0;
        p->chain[0][0] = (NbLink){0, 0};
        p->phrase[0][0] = (NbCell){46, 2, 0, 0};
        p->phrase[0][8] = (NbCell){0, NB_NONE, FX_F, 1};
        p->edited[0] = 1;
        for (int i = 0; i < 32; i++) {
            nb_pack(p->wave[0], i, nb_min(i, 31 - i));
            nb_pack(p->wave[1], i, (15 * i + 15) / 31);
        }
    }
    if (demo) {
        // Editable sound check. A short scale fragment and arpeggio give a pitch reference.
        const uint8_t offsets[8] = {0, 3, 7, 12, 10, 7, 5, 3};
        for (int ch = 0; ch < 4; ch++) {
            p->song[0][ch] = ch;
            p->song[1][ch] = ch + 4;
            p->chain[ch][0] = (NbLink){ch, 0};
            p->chain[ch][1] = (NbLink){ch, (ch < 3) ? 5 : 0};
            p->chain[ch + 4][0] = (NbLink){ch, (ch < 3) ? -2 : 0};
            p->chain[ch + 4][1] = (NbLink){ch == 0 ? 4 : ch, 0};
        }
        for (int i = 0; i < 8; i++) {
            p->phrase[0][2 * i] = (NbCell){25 + offsets[i], 0, i % 2 ? FX_W : FX_K, i % 2 ? 2 : 9};
            p->phrase[4][2 * i] = (NbCell){37 + offsets[7 - i], 8, 0, 0};
            p->phrase[3][2 * i] =
                (NbCell){(i % 4 == 2) ? 48 : 56, (i % 4 == 2) ? 5 : 3, FX_E, (i % 4 == 2) ? 0xa2 : 0x61};
        }
        p->phrase[0][3] = (NbCell){0, 255, FX_V, 0x42};
        p->phrase[0][7] = (NbCell){0, 255, FX_K, 0x02};
        p->phrase[0][15] = (NbCell){0, 255, FX_R, 0xe2};
        p->phrase[1][2] = (NbCell){20, 1, FX_C, 0x35};
        p->phrase[1][10] = (NbCell){25, 1, FX_C, 0x37};
        for (int i = 0; i < 4; i++) {
            p->phrase[2][i * 4] = (NbCell){13 + (i == 3 ? 7 : 0), 2, FX_K, 18};
            p->phrase[3][i * 4 + 3] = (NbCell){58, 3, FX_E, 0x31};
        }
        // Use instrument routing for this exercise so an exported cartridge
        // can play the same stereo image even without FM-1 mixer metadata.
        p->inst[1].pan = 2;
    }
    nb_seal(p, sizeof *p);
}
