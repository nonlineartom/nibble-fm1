; SPDX-License-Identifier: MPL-2.0
; Nibble Chip Check. Standalone ROM-only sound-register exerciser.
; No save RAM, tracker, samples, operating system or link cable required.
DEF P1 EQU $ff00
DEF LCDC EQU $ff40
DEF LY EQU $ff44
DEF NR52 EQU $ff26
DEF CHOICE EQU $ff80
DEF PREVIOUS EQU $ff81
DEF AGE EQU $ff82
DEF SERIES EQU $ff83
DEF GAP EQU $ff84
DEF COLOR EQU $ff85
DEF LENGTH EQU 72
DEF SPACE EQU 24
DEF COUNT EQU 7
DEF BASE EQU $9800
DEF STATUS EQU BASE + 12*32 + 1
DEF METER EQU STATUS + 9

SECTION "Entry", ROM0[$100]
    nop
    jp Init
    ds $150 - @, 0

SECTION "Main", ROM0[$150]
Init:
    di
    ld sp, $dfff
    ldh [COLOR], a
    xor a
    ld [$ffff], a
    ldh [NR52], a
    ldh [CHOICE], a
    ldh [PREVIOUS], a
    ldh [AGE], a
    ldh [SERIES], a
    ldh [GAP], a
    ldh a, [LCDC]
    bit 7, a
    call nz, NewFrame
    xor a
    ldh [LCDC], a
    ldh [$ff42], a
    ldh [$ff43], a
    ldh [$ff4f], a
    ld a, $e4
    ldh [$ff47], a
    ld de, Tiles
    ld hl, $8000
    ld bc, 4096
    call Copy
    ld de, Map
    ld hl, BASE
    ld bc, 1024
    call Copy
    ldh a, [COLOR]
    cp $11
    jr nz, .enable
    ld hl, BASE+16
    ld [hl], $c3  ; C, G, B in the highlighted alphabet
    inc hl
    ld [hl], $c7
    inc hl
    ld [hl], $c2
    ld a, 1
    ldh [$ff4f], a
    ld hl, BASE
    ld bc, 1024
.attributes:
    xor a
    ld [hli], a
    dec bc
    ld a, b
    or c
    jr nz, .attributes
    xor a
    ldh [$ff4f], a
    ld a, $80
    ldh [$ff68], a
    ld hl, Palette
    ld b, 8
.colors:
    ld a, [hli]
    ldh [$ff69], a
    dec b
    jr nz, .colors
.enable:
    ld a, $91
    ldh [LCDC], a
.loop:
    call NewFrame
    call ReadPad
    bit 1, a
    jp nz, .stop
    bit 3, a
    jp nz, .series
    bit 0, a
    jp nz, .solo
    ld c, -1
    ld b, a
    and $60
    jr nz, .move
    ld c, 1
    ld a, b
    and $90
    jr nz, .move
    ldh a, [GAP]
    and a
    jr z, .playing
    dec a
    ldh [GAP], a
    jr nz, .loop
    ldh a, [CHOICE]
    inc a
    call SelectRow
    jr .strike
.playing:
    ldh a, [AGE]
    and a
    jr z, .loop
    dec a
    ldh [AGE], a
    jr z, .end
    and 7
    jr nz, .loop
    call Meter
    jr .loop
.end:
    xor a
    ldh [NR52], a
    ldh a, [SERIES]
    and a
    jr z, .finished
    ldh a, [CHOICE]
    cp COUNT - 1
    jr z, .finished
    ld a, SPACE
    ldh [GAP], a
    ld de, PauseText
    jr .redraw
.finished:
    call Reset
    ld de, DoneText
    jr .redraw
.move:
    ldh a, [CHOICE]
    add c
    cp $ff
    jr nz, .wrap
    ld a, COUNT - 1
.wrap:
    cp COUNT
    jr c, .set
    xor a
.set:
    call SelectRow
.stop:
    call Reset
    ld de, ReadyText
    jr .redraw
.series:
    call Reset
    xor a
    call SelectRow
    ld a, 1
    ldh [SERIES], a
    jr .strike
.solo:
    call Reset
.strike:
    call Trigger
    ld a, LENGTH
    ldh [AGE], a
    ld de, PlayText
.redraw:
    ld hl, STATUS
    ld bc, 8
    call Copy
    call Meter
    jp .loop

Reset:
    xor a
    ldh [NR52], a
    ldh [SERIES], a
    ldh [AGE], a
    ldh [GAP], a
    ret

NewFrame:
    ldh a, [LY]
    cp 144
    jr nc, NewFrame
.wait:
    ldh a, [LY]
    cp 144
    jr c, .wait
    ret

ReadPad:
    ld a, $20
    call ReadHalf
    swap a
    ld b, a
    ld a, $10
    call ReadHalf
    or b
    ld c, a
    ld a, $30
    ldh [P1], a
    ldh a, [PREVIOUS]
    cpl
    and c
    ld b, a
    ld a, c
    ldh [PREVIOUS], a
    ld a, b
    ret
ReadHalf:
    ldh [P1], a
    REPT 6
        ldh a, [P1]
    ENDR
    cpl
    and 15
    ret

; Highlight a single menu line by selecting the inverse tiles.
SelectRow:
    ld c, a
    call RowAddress
    REPT 18
        res 7, [hl]
        inc hl
    ENDR
    ld a, c
    ldh [CHOICE], a
    call RowAddress
    REPT 18
        set 7, [hl]
        inc hl
    ENDR
    ret
RowAddress:
    ldh a, [CHOICE]
    add 4
    ld l, a
    ld h, 0
    REPT 5
        add hl, hl
    ENDR
    ld de, BASE+1
    add hl, de
    ret
Meter:
    ldh a, [AGE]
    srl a
    srl a
    srl a
    ld c, a
    ld b, 9
    ld hl, METER
.tick:
    ld a, c
    cp b
    ld a, 5
    jr c, .put
    dec a
.put:
    ld [hli], a
    dec b
    jr nz, .tick
    ret

Copy:
    ld a, [de]
    inc de
    ld [hli], a
    dec bc
    ld a, b
    or c
    jr nz, Copy
    ret

Trigger:
    ; Start each reading on a reset sound unit. All voices have one DAC
    ; routed to both sides with maximum mixer gain and no VIN.
    xor a
    ldh [NR52], a
    ld a, $80
    ldh [NR52], a
    ld a, $77
    ldh [$ff24], a
    ldh a, [CHOICE]
    cp 3
    jr z, .wave
    jr nc, .noise
    cp 2
    jr z, .pulse2
    and a
    ld a, $80
    jr z, .first
    xor a
.first:
    ldh [$ff11], a
    ld a, $11
    ldh [$ff25], a
    ld a, $f8
    ldh [$ff12], a
    ld a, $d6
    ldh [$ff13], a
    ld a, $86
    ldh [$ff14], a
    ret
.pulse2:
    ld a, $22
    ldh [$ff25], a
    ld a, $40
    ldh [$ff16], a
    ld a, $f8
    ldh [$ff17], a
    ld a, $d6
    ldh [$ff18], a
    ld a, $86
    ldh [$ff19], a
    ret
.wave:
    ; Write a complete 4-bit up/down ramp with the wave DAC off.
    ld hl, Triangle
    ld c, $30
    REPT 16
        ld a, [hli]
        ldh [c], a
        inc c
    ENDR
    ld a, $44
    ldh [$ff25], a
    ld a, $20
    ldh [$ff1c], a
    ld a, $80
    ldh [$ff1a], a
    ld a, $d6
    ldh [$ff1d], a
    ld a, $86
    ldh [$ff1e], a
    ret
.noise:
    sub 4
    ld l, a
    ld h, 0
    ld de, ClockTaps
    add hl, de
    ld a, $88
    ldh [$ff25], a
    ld a, $f8
    ldh [$ff21], a
    ld a, [hl]
    ldh [$ff22], a
    ld a, $80
    ldh [$ff23], a
    ret

Triangle:
    db $01,$23,$45,$67,$89,$ab,$cd,$ef
    db $fe,$dc,$ba,$98,$76,$54,$32,$10
ClockTaps:
    db $05,$0d,$00
Palette:
    dw $5fbb,$46ca,$41c4,$1841
ReadyText: db "READY   "
PlayText:  db "PLAYING "
PauseText: db "GAP     "
DoneText:  db "DONE    "
Tiles: INCBIN "build/chipcheck/tiles.bin"
Map:   INCBIN "build/chipcheck/screen.bin"

