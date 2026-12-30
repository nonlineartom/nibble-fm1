// SPDX-License-Identifier: MPL-2.0
// Independent pulse-reload check at the crystal rate.
`default_nettype none
`define CHIP dmg_cpu_b_gameboy.dmg
module nibble_sample;
    integer time_index = 0;
    wire [13:0] val = {`CHIP.ch1_start,`CHIP.ch1_ftick,`CHIP.ch1_frst,`CHIP.ch1_out,
                       `CHIP.ch2_start,`CHIP.ch2_ftick,`CHIP.ch2_frst,`CHIP.ch2_out};
    reg [13:0] last;
    always @(posedge dmg_cpu_b_gameboy.xi) begin
        time_index = time_index + 1;
        if (val !== last)
            $display("BOTH %0d %b %b",time_index,val[13:7],val[6:0]);
        last = val;
    end
endmodule

