// SPDX-License-Identifier: MPL-2.0
#pragma once
#include "plat.h"
#define APP_NAME "NIBBLE"
#define APP_TAGLINE "FOUR CHANNEL TRACKER"
#ifndef APP_VERSION
#define APP_VERSION "1.0 RC1"
#endif
#define APP_SPLASH_RGB RGB(193, 243, 93)
#define APP_BLOCK 128u
#define APP_TOUCH
#define APP_CANVAS_PX (240u * 240u)
#define APP_REDRAW
#define APP_FILES
#define APP_COMPANION_EXTRAS "format=nib1;slots=4;kit=nbk2"
#define APP_HOST_EXPECT
enum { OBJ_PREFS, OBJ_PANEL, OBJ_NOBJ };
#define APP_STORE_MAP {0xFC000u, 0xDE000u}

void app_init(void);
void app_ui_init(void);
void app_render(int32_t *, uint32_t, uint32_t);
void app_input_only(void);
void app_frame(void);
void app_panic(void);
void app_redraw(void);
void app_say(const char *, const char *);
int app_expect(const char *, int *);
int app_file(uint32_t, plat_file_info_t *);
int app_file_read(uint32_t, uint32_t, uint8_t *, uint32_t);
int app_file_begin(uint32_t, uint32_t);
int app_file_write(uint32_t, uint32_t, const uint8_t *, uint32_t);
int app_file_commit(uint32_t, uint32_t, uint32_t);
int app_file_delete(uint32_t);
int app_file_busy(void);
