# Packages & Individual Updates (`apk`)

`n72-alpine` packages each subsystem separately rather than bundling everything into a monolithic rootfs image. Once Linux is installed on `linux.img`, you can update individual components over Wi-Fi (`wlan0`) or USB networking (`usb0` at `192.168.7.2`) using Alpine's standard `apk` package manager without reflashing `linux.img`.

## Repository Setup

Installed systems ship:
- Signing key: `/etc/apk/keys/n72-linux.rsa.pub`
- Package repository in `/etc/apk/repositories`:

```text
https://dl-cdn.alpinelinux.org/alpine/v3.24/main
https://dl-cdn.alpinelinux.org/alpine/v3.24/community
https://n72-linux.github.io/packages/v3.24
```

Release builds set `N72_PKG_VER=X.Y.Z` (matching the coordinated `vX.Y.Z` Git tags across `n72-linux` repositories), producing versioned `X.Y.Z-r0` APK packages.

## Updating Individual Packages

```sh
# Refresh package index
apk update

# Upgrade a single component (e.g., launcher UI or GLES driver)
apk upgrade n72-ui
apk upgrade n72-gles

# Restart UI service if updated
rc-service n72-ui restart
```

## Available `n72-*` Packages

| Package | License | Contents |
|---|---|---|
| `n72-base` | MIT AND GPL-3.0-or-later | OpenRC boot services (`n72-usbnet` / `n72-usb` ConfigFS ECM + `umtprd` MTP, `n72-wifi`, `n72-zram`, `n72-audio-route`, `watchdog`), `umtprd.conf`, `asound.conf`, `n72-linux.rsa.pub` |
| `n72-gles` | MIT / Apache-2.0 | `libn72gles.so.1` (symlinked as `libEGL.so.1`, `libGLESv1_CM.so.1`, `libgbm.so.1`) |
| `n72-ui` | MIT / OFL-1.1 / Apache-2.0 | Touch launcher (`n72-ui`), OpenRC service (`supervise-daemon`), Montserrat UI fonts |
| `n72-tools` | MIT / LGPL-2.1+ | `n72-img`, `n72-player`, `n72tone`, `libgstamc.so` (GStreamer AMC decoder plugin) |
| `n72-browser` | GPL-2.0-only | Touch NetSurf browser (`netsurf-n72`) |
| `n72-retro` | GPL-3.0+ / GPL-2.0 / CC-BY-4.0 | RetroArch + GPL cores (`fceumm`, `gambatte`, `quicknes`, `gpsp`, `pcsx_rearmed`) + flat overlays |
| `n72-touchhle` | MPL-2.0 | Native ARMv6 `touchHLE` runtime + `n72-touchhle` launcher wrapper |
| `n72-debug` | MIT / Custom | Optional bring-up tools (`n72h264`, `n72mpvd`, `n72scale`, `n72amc`, `n72-kexec`, ES1 demos) |

## Kernel & Boot Image Updates

Userland packages upgrade via `apk`, while `zImage`, `s5l8720-n72.dtb`, and `n72-alpine.itb` live in `/kloader/fitImage` on the iOS partition (which Linux must never mount read-write). To update the kernel/initramfs FIT image:
- Reboot to iOS or DFU recovery and run `n72-install update-boot`, **or**
- Boot temporarily via `u-boot` DFU (`bootm 0x09000000`) or `n72-kexec`.
