// SPDX-License-Identifier: MPL-2.0
// PU1 frequency register, active latch and start line. Observe once
// per crystal cycle, before any Game Boy mixer or audio resampling.
`default_nettype none
`define CHIP dmg_cpu_b_gameboy.dmg
module nibble_sample;
    integer t = 0;
    wire [10:0] freq = {`CHIP.acc_d10, `CHIP.acc_d9, `CHIP.acc_d8, `CHIP.acc_d7,
                        `CHIP.acc_d6, `CHIP.acc_d5, `CHIP.acc_d4, `CHIP.acc_d3,
                        `CHIP.acc_d2, `CHIP.acc_d1, `CHIP.acc_d0};
    wire [6:0] nr10 = ~{`CHIP.ff10_d6_n, `CHIP.ff10_d5_n, `CHIP.ff10_d4_n,
                         `CHIP.ff10_d3_n, `CHIP.ff10_d2_n, `CHIP.ff10_d1_n, `CHIP.ff10_d0_n};
    wire [19:0] info = {nr10, freq, ~`CHIP.ch1_active_n, `CHIP.ch1_start};
    reg [19:0] last;
    always @(posedge dmg_cpu_b_gameboy.xi) begin
        t = t + 1;
        if (info !== last)
            $display("PU1 %0d %0d %0d %1b %1b", t, nr10, freq, ~`CHIP.ch1_active_n, `CHIP.ch1_start);
        last = info;
    end
endmodule

