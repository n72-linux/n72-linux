# Architecture: Modular Packaging & Firmware-Free Releases

## Design Goals

1. **Zero Proprietary Blobs in Public Repositories or Release Artifacts:** Public GitHub releases and APK packages contain only open-source binaries, scripts, and public keys.
2. **Independent Package Upgrades:** Updating UI (`n72-ui`), 3D drivers (`n72-gles`), browser (`n72-browser`), RetroArch (`n72-retro`), or `touchHLE` never requires regenerating or reflashing the entire `2048 MiB` `linux.img` ext4 image.
3. **Clean License Separation in `n72-retro`:** Public `apk-gpl` / `kit-gpl` targets package only GPL/LGPL/CC-BY cores (`retroarch`, `fceumm`, `gambatte`, `quicknes`, `gpsp`, `pcsx_rearmed`). Non-commercial cores (`snes9x2002`, `snes9x2005`, `picodrive`, `mame2003_plus`) remain opt-in for local personal builds only.

## Two-Layer Boot & Root Assembly

- **Public Build (`N72_FIRMWARE_MODE=none`, default in CI & `n72-alpine/build.sh`):**
  - Produces `initramfs-base.cpio.gz` (contains BusyBox, Dropbear binary without host keys, `kexec`, `n72-img`, init scripts — **zero** `/lib/firmware` files) and `linux-root-alpine-base.strm.gz`.
  - `n72-base` ships `/etc/apk/keys/n72-linux.rsa.pub` and points `/etc/apk/repositories` to `https://n72-linux.github.io/packages/v3.24`.
- **On-Device Personalization (`n72-install prepare` / `install`):**
  - Extracts firmware blobs locally from the user's own iPod touch 2G into `local/firmware/`.
  - Generates a compressed `newc` CPIO firmware overlay (`lib/firmware/...`, host SSH key, optional Wi-Fi config) and appends it as a standard multi-member gzip stream onto `initramfs-base.cpio.gz`, then packs `n72-alpine.itb` with `mkimage`.
  - Streams `linux-root-alpine-base.strm.gz` into `linux.img` and copies `/lib/firmware/` + device credentials into the root filesystem.
