# Architecture: Untethered Boot Chain & DRAM Map

## Cold-Boot Execution Flow

1. **BootROM -> LLB -> iBoot (`iOS 4.2.1` untether):** Starts the XNU kernel and invokes PID 1 (`/sbin/launchd`).
2. **`/sbin/launchd` (jailbreak shim) -> `/usr/lib/kern_sploit`:** Runs before real iOS daemons start. If `/sbin/punchd.real` is needed for stock iOS, `kern_sploit` launches it via `execve`.
3. **Interactive OS Picker (`/sbin/n72-picker`):**
   - Renders the dual-OS selection menu on the CLCD framebuffer (`< 128 KiB` binary).
   - Reads `/kloader/boot.cfg` (`default=ios|linux`, `timeout=0..30`).
   - Polls hardware buttons (`Vol +` / `Vol -`, `Home`, `Power`); holding `Vol -` during startup bypasses countdown straight to iOS.
4. **Kernel Entry (`payload.S`):**
   - `kern_sploit.c` validates `/kloader/u-boot.bin` and `/kloader/fitImage` and attaches `/usr/lib/hfs_mdb` to `/dev/vn0`, triggering kernel execution on `mount("hfs")`.
   - Stages `u-boot.bin` at `0x0b000000` and `fitImage` (`n72-alpine.itb`) at `0x09000000`, installs the clean-room sandbox hook (`sb_hook.S`), and disables the MMU/caches at the reboot vector.
5. **U-Boot (`apple_n72_defconfig`):**
   - `CONFIG_BOOTCOMMAND` runs `if iminfo 0x09000000; then bootm 0x09000000; fi; dfu 0 ram 0; bootm 0x09000000`.
   - When `fitImage` is already staged at `0x09000000`, `bootm` immediately boots `zImage` + `s5l8720-n72.dtb` + `initramfs` (`kernel` loaded at `0x08000000`).
6. **Initramfs -> Root Filesystem (`switch_root`):**
   - Loads `s5l8720-fmss/*.seq` and `apple/z2-n72*.bin`, attaches `/private/var/linux.img` (`/mnt/data/linux.img` on `/dev/nanddata`) as `/dev/nandlinux` via `n72-yaftl`, mounts ext4 read-write, and runs `switch_root /newroot /sbin/init`.
   - Falls back to rescue SSH on `usb0` (`192.168.7.2`) if `ramroot` is passed or `linux.img` fails to mount.

## Key DRAM Addresses (`128 MiB`: `0x08000000 - 0x0fffffff`)

| Address Range | Size | Purpose |
|---|---|---|
| `0x08000000 - 0x08000fff` | `4 KiB` | `/memreserve/` LLB wake stub, `XSOM`/`PSUS` (`+0x80`), AES sleep token (`+0x90`), Linux kernel load base |
| `0x08400000` | — | U-Boot `CUSTOM_SYS_INIT_SP_ADDR` |
| `0x09000000` | `<= 16 MiB` | `CONFIG_SYS_LOAD_ADDR` (`fitImage` staging & DFU RAM buffer) |
| `0x0a000000` | — | U-Boot DWC2 uncached OTG descriptor buffer |
| `0x0b000000` | — | U-Boot `CONFIG_TEXT_BASE` |
| `0x0fc00000 - 0x0fc95fff` | `600 KiB` | Boot framebuffer (`simple-framebuffer` -> `n72-clcd` `320x480x4` `x8r8g8b8`, `no-map`) |
