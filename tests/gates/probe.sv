// SPDX-License-Identifier: MPL-2.0
// Observe the four unfiltered DAC inputs. One row per value change.
`default_nettype none
module nibble_sample;
    integer t=0;
    wire [15:0] pins = {dmg_cpu_b_gameboy.dmg.ch1_out,
                        dmg_cpu_b_gameboy.dmg.ch2_out,
                        dmg_cpu_b_gameboy.dmg.ch3_out,
                        dmg_cpu_b_gameboy.dmg.ch4_out};
    reg [15:0] previous;
    always @(posedge dmg_cpu_b_gameboy.xi) begin
        t = t + 1;
        if (pins !== previous) $display("DAC %0d %04h",t,pins);
        previous = pins;
    end
endmodule

