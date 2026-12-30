#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
cc -std=c99 -Ifm1 -O2 -g -Wall -Wextra -Werror -ffp-contract=off \
  -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer \
  tests/engine_test.c fm1/engine.c fm1/project.c fm1/tone.c -lm -o build/engine_test
build/engine_test
