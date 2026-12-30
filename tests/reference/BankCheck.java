// SPDX-License-Identifier: MPL-2.0
// Supply all 16 four-bit levels and a complete bank to the unmodified
// LSDj Patcher sample packer. This program never reads a ROM or any audio.
package kitEditor;

import java.security.MessageDigest;
import java.util.Arrays;

public final class BankCheck {
    public static void main(String[] args) throws Exception {
        int[] frames = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 913};
        Sample[] hits = new Sample[15];
        for (int i = 0; i < 15; i++) {
            short[] pcm = new short[frames[i] * 32];
            for (int j = 0; j < pcm.length; j++) {
                int level = (j * 5 + i * 3 + j / 7) % 16;
                pcm[j] = (short)((level - 8) * 4096);
            }
            hits[i] = new Sample(pcm, "N" + i);
        }
        int[] size = new int[15];
        byte[] bank = new byte[16384];
        sbc.compile(bank, hits, size, false);
        for (int i = 0; i < 15; i++)
            if (size[i] != frames[i] * 16) throw new AssertionError("Length of hit " + i);
        byte[] audio = Arrays.copyOfRange(bank, 0x60, bank.length);
        for (byte b : MessageDigest.getInstance("SHA-256").digest(audio)) System.out.printf("%02x", b & 255);
        System.out.println();
    }
}
