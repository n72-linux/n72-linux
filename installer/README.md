# `n72-install`

Pure-Python (zero external runtime dependencies) firmware extractor and untethered dual-boot installer for the iPod touch 2G (`N72AP`).

See the full step-by-step walkthrough in **[docs/guide/installation.md](../docs/guide/installation.md)**.

## Commands

- **`n72-install download`**: Downloads and SHA-256 verifies published firmware-free assets from `n72-linux` GitHub Releases (e.g. `--release v1.0.0 --out local/release`).
- **`n72-install extract`**: Extracts and SHA-256 verifies all 20 Apple/Broadcom firmware blobs (`s5l8720-fmss/*.seq`, `apple/amc-*.bin`, `apple-mbx/vgp.bin`, `brcm/BCM.apple,n72.hcd`, `brcm/brcmfmac4325-sdio.{bin,txt}`, `apple/z2-n72.bin`, `apple/z2-n72-cal.bin`) from your jailbroken iPod over SSH (or `--offline-dump <dir>`).
- **`n72-install prepare`**: Builds a personalized `initramfs` (appending a `newc` CPIO firmware overlay onto `initramfs-base.cpio.gz`) and packs `fitImage` with `mkimage`.
- **`n72-install install`**: Atomically deploys `n72-picker`, `kern_sploit`, `N72Boot.bundle`, `u-boot.bin`, `fitImage`, and `boot.cfg` over SSH and optionally preallocates `/private/var/linux.img` with `n72-mkimg`.
- **`n72-install update-boot`**: Updates `/kloader/u-boot.bin` and/or `/kloader/fitImage` cleanly.
- **`n72-install uninstall`**: Removes the boot hook and restores stock iOS 4.2.1 boot.
