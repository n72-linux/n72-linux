# Installation Guide (`n72-install`)

> **Important:** `n72-install` runs against a **jailbroken iPod touch 2G (MC, `N72AP`, iOS 4.2.1)** with OpenSSH installed (or via a DFU SSH ramdisk), or from a pre-extracted dump directory (`--offline-dump`). No proprietary Apple or Broadcom firmware is distributed with `n72-linux` — `n72-install` extracts those files directly from your device on your computer.

## Prerequisites

1. **iPod touch 2nd generation (MC model, `N72AP`, S5L8720)** running jailbroken iOS 4.2.1 with:
   - OpenSSH server (reachable over Wi-Fi, or USB via `iproxy 2222 22`)
   - PreferenceLoader (for **Settings -> OS Picker**; optional if using only `boot.cfg` or hardware volume keys)
2. **Host machine** (macOS or Linux) with Python 3.10+, `mkimage` (from `u-boot` or Homebrew `u-boot-tools`), and `dtc` (device tree compiler).
3. **Decrypted kernelcache** if your device's `/System/Library/Caches/com.apple.kernelcaches/kernelcache` is encrypted Img3 (pass `--kernelcache /path/to/kernelcache.dec`, or `--kc-iv` and `--kc-key`).

## Quick Start

### Step 0 — Download a verified release

To install from published `n72-linux` GitHub Releases without compiling from source, download and verify `SHA256SUMS.txt` + all firmware-free assets:

```sh
./installer/n72-install download --release v1.0.0 --out local/release
```

### Step 1 — Extract firmware from your iPod

Over USB (`iproxy 2222 22` running in another terminal, or pass `--usb`):

```sh
./installer/n72-install extract --host 127.0.0.1 --port 2222 \
    --kernelcache path/to/kernelcache.dec \
    --out local/firmware
```

Or from an already-pulled `ios-dump` directory:

```sh
./installer/n72-install extract --offline-dump local/ios-dump --out local/firmware
```

Extracted files placed in `local/firmware/`:

- `s5l8720-fmss/{read,program,erase,readid,reset,readbl}.seq`
- `apple/amc-*.bin` (8 AMC audio codec images)
- `apple-mbx/vgp.bin` (PowerVR MBX Lite VGP vertex microcode)
- `apple/z2-n72.bin` & `apple/z2-n72-cal.bin` (Zephyr2 multitouch firmware + factory calibration)
- `brcm/brcmfmac4325-sdio.{bin,txt}` (BCM4325 Wi-Fi firmware & NVRAM)
- `brcm/BCM.apple,n72.hcd` (BCM4325 Bluetooth patch)

### Step 2 — Prepare personalized boot images

Takes the firmware-free boot artifacts (`zImage`, `s5l8720-n72.dtb`, and `initramfs-base.cpio.gz`), injects your extracted `local/firmware`, optional SSH public key (`--ssh-pubkey`), and optional Wi-Fi credentials (`--wifi-ssid` / `--wifi-psk`), and builds a personalized initramfs (`initramfs-n72.cpio.gz`) and FIT image (`fitImage`):

```sh
./installer/n72-install prepare \
    --firmware local/firmware \
    --release-dir local/release \
    --ssh-pubkey ~/.ssh/id_ed25519.pub \
    --out local/prepared
```

*(Omit `--release-dir` if you built `zImage`, `s5l8720-n72.dtb`, and `initramfs-base.cpio.gz` locally in `build/`.)*

### Step 3 — Install dual-boot stack to the iPod

```sh
./installer/n72-install install \
    --host 127.0.0.1 --port 2222 \
    --release-dir local/release \
    --prepared local/prepared
```

This atomically installs:
- `/sbin/n72-picker` (interactive framebuffer OS Picker, verified `< 131072` bytes)
- `/usr/lib/kern_sploit` (backs up original to `/usr/lib/kern_sploit.bak`)
- `/Library/PreferenceBundles/N72Boot.bundle` & PreferenceLoader entry (**Settings -> OS Picker**)
- `/kloader/u-boot.bin`, `/kloader/fitImage` (from prepared `fitImage` or `n72-alpine.itb`), and `/kloader/boot.cfg`
- Preallocates `/private/var/linux.img` using `n72-mkimg` (`2048 MiB` default)

Then boot via the **Rescue Initramfs** (`usb0` `192.168.7.2`) to stream `linux-root-alpine-base.strm.gz` into `linux.img` with `n72-img install` (which writes into the active `/dev/nandlinux` image), and optionally install individual updates via `apk`.

## Uninstalling cleanly

To remove the Linux boot hook and restore stock iOS 4.2.1 boot without touching your iOS data:

```sh
./installer/n72-install uninstall --host 127.0.0.1 --port 2222
```
