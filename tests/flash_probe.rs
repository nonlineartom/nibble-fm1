// SPDX-License-Identifier: MPL-2.0
// Test instrumentation for a private build of fm1-emu 0.6.1.
// Observe the sequences specified by felucca-bsp chip/fm1_flash.h.
// These are synthetic register responses, not a flash timing model.
#[derive(Debug)]
pub struct FlashProbe {
    initial: u32,
    delay: u32,
    left: u32,
    source: u32,
    reset_reads: u32,
    stage: u8,
    refused: u32,
    stalled: u32,
    windows: u32,
    data_checks: u64,
    code_checks: u64,
}

impl FlashProbe {
    pub fn new() -> Self {
        let setting = |key| std::env::var(key).unwrap().parse::<u32>().unwrap();
        FlashProbe {
            initial: (setting("NB_FLASH_MODE") << 8) | 1,
            delay: setting("NB_FLASH_WAIT"),
            source: setting("NB_RESET"),
            left: 0,
            reset_reads: 0,
            stage: 0,
            refused: 0,
            stalled: 0,
            windows: 0,
            data_checks: 0,
            code_checks: 0,
        }
    }

    pub fn reset_source(&mut self) -> u32 {
        self.reset_reads += 1;
        self.source
    }

    // Read the old state. Insert busy responses at each polling loop.
    pub fn read(&mut self) -> u32 {
        if self.stage == 0 {
            if matches!(self.initial >> 8, 6 | 7) {
                self.refused += 1;
            } else {
                self.stage = 1;
                self.left = self.delay;
            }
            return self.initial;
        }
        assert!(matches!(self.stage, 1 | 3), "extra controller read");
        let value = if self.stage == 1 { self.initial } else { 0 };
        if self.left != 0 {
            self.stalled += 1;
            self.left -= 1;
            return value | (1 << 31);
        }
        self.stage += 1;
        value
    }

    pub fn write(&mut self, value: u32) {
        match self.stage {
            2 => {
                assert_eq!(value, 0, "expected flash controller off");
                self.stage = 3;
                self.left = self.delay;
            }
            4 => {
                assert_eq!(value, self.initial, "controller was not restored");
                self.windows += 1;
                self.stage = 0;
            }
            _ => panic!("controller write while busy, unsupported mode or missing read"),
        }
    }

    #[inline(always)]
    pub fn data(&mut self, address: u32) {
        self.data_checks += 1;
        assert!(
            self.stage < 3,
            "XIP access with controller off at {address:#x}"
        );
    }

    #[inline(always)]
    pub fn instruction(&mut self, pc: u32) {
        self.code_checks += 1;
        assert!(
            self.stage < 3,
            "XIP instruction with controller off at {pc:#x}"
        );
    }

    pub fn report(&self) {
        assert_eq!(self.stage, 0, "incomplete flash operation");
        assert_eq!(self.reset_reads, 1);
        assert_eq!(self.stalled, 2 * self.windows * self.delay);
        println!(
            "NB_PROBE windows={} stalls={} refused={} reads={} fetches={}",
            self.windows, self.stalled, self.refused, self.data_checks, self.code_checks
        );
    }
}

#[cfg(test)]
mod tests {
    use super::FlashProbe;
    fn switched_off() -> FlashProbe {
        let mut probe = FlashProbe::new();
        assert_eq!(probe.read(), 0x101);
        assert_eq!(probe.read(), 0x8000_0101);
        assert_eq!(probe.read(), 0x101);
        probe.write(0);
        probe
    }
    #[test]
    #[should_panic(expected = "XIP instruction")]
    fn bad_code() {
        switched_off().instruction(0x0200_0100);
    }
    #[test]
    #[should_panic(expected = "XIP access")]
    fn bad_read() {
        switched_off().data(0x0200_0900);
    }
    #[test]
    #[should_panic(expected = "while busy")]
    fn early_restore() {
        switched_off().write(0x101);
    }
    #[test]
    #[should_panic(expected = "not restored")]
    fn lost_mode() {
        let mut p = switched_off();
        p.read();
        p.read();
        p.write(0x001);
    }
    #[test]
    fn restored() {
        let mut p = switched_off();
        assert_eq!(p.read(), 0x8000_0000);
        assert_eq!(p.read(), 0);
        p.write(0x101);
        p.instruction(0x0200_0100);
        p.data(0x0200_0900);
        assert_eq!(p.reset_source(), 32);
        p.report();
    }
}
