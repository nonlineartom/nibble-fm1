#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
set -eu
cd "$(dirname "$0")/.."
cache="${NIBBLE_CACHE:-$PWD/../.cache/nibble}"
base="$cache/base"
mkdir -p build
if ! test -r fm1/build/gen/felucca_font.h; then tools/build --host; fi
cc -std=c99 -O1 -g -ffp-contract=off -DPLAT_HOST -DFM1B_COMPANION=1 \
  -DFM1B_LCD_PANEL=1 -DFM1B_HEADPHONES=1 -DFM1B_BACKLIGHT=1 -DFM1B_MIRROR=1 \
  -DFM1B_UAC=1 -DFM1B_UAC_OUT=1 -DFM1B_UAC_CH=6 -DFM1B_UAC_2CH=1 -DFM1B_BUILD=1 \
  -I"$base/host" -I"$base/device" -I"$base/include" -I"$base/lib" -Ifm1 -Ifm1/build/gen \
  -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer \
  tests/panel_test.c fm1/engine.c fm1/project.c fm1/tone.c -lm -o build/panel_test
build/panel_test "$@"
