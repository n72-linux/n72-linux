# n72-linux

Linux, U-Boot, GPU drivers, Alpine userspace, and untethered dual-boot tooling for the **Apple iPod touch (2nd generation)** (`N72AP`, Samsung `S5L8720`, ARM1176JZF-S + 128 MiB SDRAM).

> **Zero Proprietary Blobs Policy:** None of the `n72-linux` repositories contain Apple firmware, microcode, private keys, or non-commercial emulator cores. The [`n72-install`](installer/README.md) tool extracts all required device firmware directly from your own jailbroken iPod touch 2G before assembling the bootable images locally.

**Want to install it?** Follow the step-by-step **[Installation Guide](docs/guide/installation.md)** using the [`v1.0.0` release assets](https://github.com/n72-linux/n72-linux/releases/tag/v1.0.0), then check the **[First-Boot & Usage Guide](docs/guide/getting-started.md)**.

## Hardware Support Status (`linux` `7.3.6` branch `n72`)

| Subsystem | Hardware / Driver | Status | Notes |
|---|---|---|---|
| CPU & Clocks | ARM1176JZF-S (`533 MHz` / low-voltage idle), `clk-s5l8720-gate`, `cpuidle-s5l8720` | Working | `apple,n72-core-voltage` scales DOWN0 to `1.05 V` when panel/USB off |
| Power Management | Dialog D1759 PMU (`apple-n72-pmu-core`), suspend (`pm-n72.c`) | Working | `s2idle` default; `deep` (`XSOM`/`PSUS` + AES-128-UID LLB wake token) supported |
| Display & Backlight | MIPI DSI panel (`n72-lcd`) + 3-layer CLCD (`n72-clcd`, `n72-clcd-mie`, `n72-clcd-video`) | Working | KMS: `XRGB8888` primary, `ARGB8888`/`ARGB1555`/`ARGB4444` overlays, `NV12` video, `GAMMA_LUT` Night Shift, MIE |
| GPU (3D) | PowerVR MBX Lite (`apple-mbx` DRM render node) + [`n72-gles`](https://github.com/n72-linux/n72-gles) | Working | GLES 1.1 / EGL 1.4 / GBM (VGP T&L, fog, MSAA, multitexturing, DOT3, PVRTC/paletted, MT); needs `apple-mbx/vgp.bin` |
| NAND Storage | S5L8720 FMSS + clean-room VSVFL/YAFTL (`n72-yaftl` -> `/dev/nandlinux`) | Working | Image-backed ext4 inside `linux.img` on iOS `/private/var` (`/dev/nanddata`) |
| Touchscreen | Zephyr2 SPI multitouch (`zephyr2` over `spi-s5l8720` w/ PIO/DMA) | Working | Requires `apple/z2-n72.bin` & `apple/z2-n72-cal.bin` |
| Wi-Fi | Broadcom BCM4325B0 SDIO (`s5l8900-sdio`, `brcmfmac`) | Working | Requires `brcm/brcmfmac4325-sdio.{bin,txt}` |
| Bluetooth | Broadcom BCM4325 UART1 HCI (`hci_bcm`, A2DP via `bluez-alsa`) | Working | Requires `brcm/BCM.apple,n72.hcd` |
| Audio | S5L8720 I2S0 + CS42L58 codec + LM48821 speaker amp + AMC (`s5l8720-amc`) | Working | Headphone jack detect (`cd3272-mikey`), hardware MP3/AAC/ALAC decode |
| Video Decode / Scaler | S5L8720 H.264, MPVD (MPEG-4), V4L2 mem2mem scaler | Working | Hardware NV12 decode + overlay scanout in `n72-player` |
| Sensors & Input | LIS331DL accelerometer (`lis3lv02d`), ISL29003 ALS (3-curve calibrated + auto-brightness), `pinctrl-s5l8720` + buttons | Working | Home, Power, Vol+, Vol-, `s5l8720_wdt` watchdog + ARM1176 PMU |
| USB Gadget | DWC2 OTG (`s5l8720-otgphy`, ConfigFS ECM `usb0` + FunctionFS `umtprd`) | Working | Switchable `net` (`192.168.7.2`) & `mtp` modes (`n72-usb` / UI Settings > USB), rescue ECM |

## Repositories in [`github.com/n72-linux`](https://github.com/n72-linux)

| Repository | Role | Default Branch |
|---|---|---|
| [`n72-linux`](https://github.com/n72-linux/n72-linux) | Consolidated documentation, architecture notes, and `n72-install` host tool | `main` |
| [`linux`](https://github.com/n72-linux/linux) | Linux kernel fork for `S5L8720` / `N72AP` (forked from `freemyipod/linux`) | `n72` |
| [`u-boot`](https://github.com/n72-linux/u-boot) | U-Boot bootloader for `N72AP` (forked from `freemyipod/u-boot`; `apple_n72_defconfig`) | `n72` |
| [`n72-uboot-loader`](https://github.com/n72-linux/n72-uboot-loader) | Untethered iOS 4.2.1 `kern_sploit` hook, framebuffer OS Picker, and Settings bundle | `main` |
| [`n72-alpine`](https://github.com/n72-linux/n72-alpine) | Alpine `v3.24` (`armhf`, ARMv6 VFPv2) rootfs, initramfs, device tools, and APK packaging | `main` |
| [`n72-gles`](https://github.com/n72-linux/n72-gles) | OpenGL ES 1.1 + EGL + GBM implementation for PowerVR MBX Lite | `main` |
| [`n72-ui`](https://github.com/n72-linux/n72-ui) | Touch home launcher, app switcher, settings, media/files UI (LVGL 9) | `main` |
| [`n72-browser`](https://github.com/n72-linux/n72-browser) | Touch web browser frontend over NetSurf 3.11 | `main` |
| [`n72-retro`](https://github.com/n72-linux/n72-retro) | RetroArch + GPL-compatible libretro cores tuned for ARM1176 | `main` |
| [`n72-string`](https://github.com/n72-linux/n72-string) | ARM1176 assembly `memset`/`memcmp` drop-in (`musl` / `n72-gles`) | `main` |
| [`touchHLE`](https://github.com/n72-linux/touchHLE) | Native ARMv6 backend for running legacy iPhone OS apps on `N72` (forked from `touchHLE/touchHLE`) | `n72-native` |
| [`packages`](https://github.com/n72-linux/packages) | Signed public Alpine `armhf` APK package repository (`n72-linux.github.io/packages`) | `main` |

## Documentation

- **User Guides**
  - [Installation Guide (`n72-install`)](docs/guide/installation.md)
  - [First-Boot & Usage Guide](docs/guide/getting-started.md)
  - [Untethered OS Picker](docs/guide/os-picker.md)
  - [Packages & Individual Updates (`apk`)](docs/guide/packages-and-updates.md)
  - [Building Everything from Source](docs/guide/building.md)
  - [Rescue Initramfs & DFU Recovery](docs/guide/recovery.md)
- **Architecture**
  - [Untethered Boot Chain & DRAM Map](docs/architecture/boot-chain.md)
  - [NAND Access: FMSS, VSVFL, YAFTL, and `linux.img`](docs/architecture/storage-nand.md)
  - [Graphics Stack: CLCD KMS, MBX Lite, and `n72-gles`](docs/architecture/graphics-stack.md)
  - [Audio & Video Stack: AMC, CS42L58, H.264/MPVD, and Scaler](docs/architecture/media-audio.md)
  - [Modular Packaging & Firmware-Free Releases](docs/architecture/packaging.md)
- **Hardware Reference**
  - [S5L8720 SoC, Clocks, and Power Domains](docs/hardware/soc-s5l8720.md)
  - [Display, Panel (`n72-lcd`), and Touchscreen (`zephyr2`)](docs/hardware/display-and-touch.md)
  - [Wireless (`BCM4325`) & Power (`D1759` PMU)](docs/hardware/wireless-and-pmu.md)
- **History**
  - [Bring-up Roadmap & Milestones](docs/history/roadmap-and-milestones.md)

## Releases (`vX.Y.Z`)

`n72-linux` uses coordinated semantic version tags (`v1.0.0`, etc.) across all organization repositories:

- **Boot & Rootfs Artifacts:** Published as firmware-free release assets on [`n72-linux/n72-linux` Releases](https://github.com/n72-linux/n72-linux/releases) (`zImage`, `s5l8720-n72.dtb`, `u-boot.bin`, `initramfs-base.cpio.gz`, `linux-root-alpine-base.strm.gz`, loader binaries, and `SHA256SUMS.txt`).
- **Modular Userland APKs:** Published to the signed Alpine repository at `https://n72-linux.github.io/packages/v3.24` ([`n72-linux/packages`](https://github.com/n72-linux/packages)).
