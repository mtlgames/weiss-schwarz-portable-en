# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon next (phase 0 setup done 2026-12-27). The builds are still unmodified copies.
- **Done:** repo wired (check, build, smoke, pre-commit hook), both editions build and cold-boot to the title menu in PPSSPPHeadless.
- **Next (phase 1):**
  - Unpack `USRDIR/FILES/_FINAL.BRH` + `__FINAL.BRP` (and the `_VOICE` pair). The BRP starts with a compiled Lua 5.1 chunk, so scripts and probably text are Lua bytecode. The BRH starts with u32 count 0x2c84 twice, then what look like offsets.
  - `INSDIR/INSTALL.BIN` (639 MB) is a PGD file, probably the data-install copy of the archives: find out what it holds and whether a patch must touch it.
  - Decrypt the EBOOTs with `pyeboot.decrypt` (plain ELF, 1,937,393 bytes). `BOOT.BIN` starts with zeros, not an ELF header.
  - Survey graphics text; look for earlier fan patches.
- **Facts so far:** the two discs differ only in EBOOT.BIN, PARAM.SFO, UMD_DATA.BIN, ICON0.PNG, PIC0.PNG and PIC1.PNG. The decrypted EBOOTs differ in 66 bytes: two spots near 0x23a48-0x23af8 and one byte at 0x17d560 (probably the edition flag). Disc IDs: Weiss ULJS00422, Schwarz ULJS00420.
- **Boot route:** `tools/routes/boot.txt` (Start at frame 2400; cross does nothing on the title screen). Title menu: はじめから / つづきから / データインストール.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`), since the run is unattended. Input reaches the game in the headless emulator.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
