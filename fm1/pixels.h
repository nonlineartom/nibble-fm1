// SPDX-License-Identifier: MPL-2.0
// Original small capitals and numerals for a 240 x 240 TFT. Five bits per row.
// Three optical sizes. No extracted console bitmaps.
static const uint8_t nb_glyph[96][7] = {['!'] = {4, 4, 4, 4, 4, 0, 4},
                                        ['"'] = {10, 10, 10},
                                        ['#'] = {10, 10, 31, 10, 31, 10, 10},
                                        ['$'] = {4, 15, 20, 14, 5, 30, 4},
                                        ['%'] = {17, 17, 2, 4, 8, 17, 17},
                                        ['&'] = {12, 18, 20, 8, 21, 18, 13},
                                        [39] = {4, 4, 8},
                                        ['('] = {2, 4, 8, 8, 8, 4, 2},
                                        [')'] = {8, 4, 2, 2, 2, 4, 8},
                                        ['*'] = {0, 4, 21, 14, 21, 4, 0},
                                        ['+'] = {0, 4, 4, 31, 4, 4, 0},
                                        [','] = {0, 0, 0, 0, 0, 4, 8},
                                        ['-'] = {0, 0, 0, 14, 0, 0, 0},
                                        ['.'] = {0, 0, 0, 0, 0, 6, 6},
                                        ['/'] = {1, 1, 2, 4, 8, 16, 16},
                                        ['0'] = {14, 17, 19, 21, 25, 17, 14},
                                        ['1'] = {4, 12, 4, 4, 4, 4, 14},
                                        ['2'] = {14, 17, 1, 6, 8, 16, 31},
                                        ['3'] = {30, 1, 1, 14, 1, 1, 30},
                                        ['4'] = {2, 6, 10, 18, 31, 2, 2},
                                        ['5'] = {31, 16, 16, 30, 1, 1, 30},
                                        ['6'] = {14, 16, 16, 30, 17, 17, 14},
                                        ['7'] = {31, 1, 2, 4, 8, 8, 8},
                                        ['8'] = {14, 17, 17, 14, 17, 17, 14},
                                        ['9'] = {14, 17, 17, 15, 1, 1, 14},
                                        [':'] = {0, 6, 6, 0, 6, 6, 0},
                                        [';'] = {0, 6, 6, 0, 0, 4, 8},
                                        ['<'] = {1, 2, 4, 8, 4, 2, 1},
                                        ['='] = {0, 0, 31, 0, 31, 0, 0},
                                        ['>'] = {16, 8, 4, 2, 4, 8, 16},
                                        ['?'] = {14, 17, 1, 2, 4, 0, 4},
                                        ['@'] = {14, 17, 23, 21, 23, 16, 14},
                                        ['A'] = {14, 17, 17, 31, 17, 17, 17},
                                        ['B'] = {30, 17, 17, 30, 17, 17, 30},
                                        ['C'] = {15, 16, 16, 16, 16, 16, 15},
                                        ['D'] = {30, 17, 17, 17, 17, 17, 30},
                                        ['E'] = {31, 16, 16, 30, 16, 16, 31},
                                        ['F'] = {31, 16, 16, 30, 16, 16, 16},
                                        ['G'] = {15, 16, 16, 19, 17, 17, 15},
                                        ['H'] = {17, 17, 17, 31, 17, 17, 17},
                                        ['I'] = {14, 4, 4, 4, 4, 4, 14},
                                        ['J'] = {7, 2, 2, 2, 2, 18, 12},
                                        ['K'] = {17, 18, 20, 24, 20, 18, 17},
                                        ['L'] = {16, 16, 16, 16, 16, 16, 31},
                                        ['M'] = {17, 27, 21, 21, 17, 17, 17},
                                        ['N'] = {17, 25, 25, 21, 19, 19, 17},
                                        ['O'] = {14, 17, 17, 17, 17, 17, 14},
                                        ['P'] = {30, 17, 17, 30, 16, 16, 16},
                                        ['Q'] = {14, 17, 17, 17, 21, 18, 13},
                                        ['R'] = {30, 17, 17, 30, 20, 18, 17},
                                        ['S'] = {15, 16, 16, 14, 1, 1, 30},
                                        ['T'] = {31, 4, 4, 4, 4, 4, 4},
                                        ['U'] = {17, 17, 17, 17, 17, 17, 14},
                                        ['V'] = {17, 17, 17, 17, 17, 10, 4},
                                        ['W'] = {17, 17, 17, 21, 21, 27, 17},
                                        ['X'] = {17, 17, 10, 4, 10, 17, 17},
                                        ['Y'] = {17, 17, 10, 4, 4, 4, 4},
                                        ['Z'] = {31, 1, 2, 4, 8, 16, 31},
                                        ['['] = {14, 8, 8, 8, 8, 8, 14},
                                        [92] = {16, 16, 8, 4, 2, 1, 1},
                                        [']'] = {14, 2, 2, 2, 2, 2, 14},
                                        ['^'] = {4, 10, 17},
                                        ['_'] = {0, 0, 0, 0, 0, 0, 31}};
static int nb_char_width(int size) {
    return size == 2 ? 12 : size == 1 ? 8 : 6;
}
static int nb_px_text(int x, int y, const char *s, int size, uint16_t color) {
    int adv = nb_char_width(size);
    int full = nb_strlen(s);
    for (int i = 0; i < full && x < 240; i++, x += adv) {
        int k = (uint8_t)s[i];
        if (k >= 97 && k <= 122)
            k -= 32;
        if (k <= 32 || k >= 96)
            continue;
        const uint8_t *g = nb_glyph[k];
        for (int a = 0; a < 7; a++) {
            int bits = g[a], h = size == 2 ? 2 : size == 1 && (a == 1 || a == 5) ? 2 : 1;
            int top = y + (size == 2 ? 2 * a : size == 1 ? a + (a >= 2) + (a >= 6) : a);
            for (int b = 0; b < 5; b++)
                if (bits & (16 >> b)) {
                    if (!size)
                        cv_pset(x + b, top, color);
                    else {
                        int w = size == 2 ? 2 : 1 + (b == 0 || b == 4);
                        cv_rect(x + (size == 2 ? b * 2 : b + (b > 0)), top, w, h, color);
                    }
                }
        }
    }
    return x;
}
static void nb_center(int x, int y, const char *s, int size, uint16_t fg) {
    nb_px_text(x - (nb_strlen(s) * nb_char_width(size) - 1) / 2, y, s, size, fg);
}
static char nb_digit(int d) {
    return "0123456789ABCDEF"[d & 15];
}
static void nb_hex(char *dst, int v) {
    dst[0] = nb_digit(v >> 4);
    dst[1] = nb_digit(v);
    dst[2] = 0;
}
static void nb_int(char *dst, int v) {
    char tmp[12];
    int n = 0;
    if (v < 0) {
        *dst++ = '-';
        v = -v;
    }
    do {
        tmp[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v > 0 && n < 10);
    while (n)
        *dst++ = tmp[--n];
    *dst = 0;
}
static void nb_signed(char *dst, int v) {
    if (v > 0)
        *dst++ = '+';
    nb_int(dst, v);
}
static void nb_two(int x, int y, int n, int size, uint16_t color) {
    char tmp[3];
    nb_hex(tmp, n);
    nb_px_text(x, y, tmp, size, color);
}
static void nb_name(char *buf, int n, int type) {
    if (n == 0)
        nb_strn(buf, "---", 3);
    else if (type == KIT)
        nb_hex(buf, n);
    else if (n == NB_CUT)
        nb_strn(buf, "OFF", 3);
    else if (type == SPEECH)
        nb_strn(buf, songdata.word[nb_limit(n - 1, 0, 13)].name, 4);
    else
        nb_note_label(buf, n, type);
}
