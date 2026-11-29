# First-Boot & Usage Guide

Once you have installed `n72-linux` using the [Installation Guide](installation.md), here is how to connect to the iPod, copy files, install optional apps/emulators, and dual-boot back to iOS.

---

## 1. Connecting & Transferring Files

### Wi-Fi
- Open **Settings → Wi-Fi** on the touchscreen to scan and join a network (if you did not already embed `--wifi-ssid` / `--wifi-psk` during `n72-install prepare`).

### USB Networking (`net` mode — default)
When plugged into USB in default `net` mode, the iPod exposes CDC Ethernet (`usb0`) at **`192.168.7.2`**.
- Assign `192.168.7.1/24` on your computer's USB Ethernet adapter, then connect over key-based SSH:
  ```sh
  ssh root@192.168.7.2
  ```
  *(You can also SSH over Wi-Fi using the IP address shown in **Settings → Wi-Fi**.)*

### USB File Transfer (`mtp` mode)
To drag and drop music, videos, ROMs, or `.ipa` files without SSH:
1. Open **Settings → USB** on the iPod and switch from **Net** to **MTP**.
2. Your computer sees `"iPod touch 2G"` exposing `/` read-write (use Finder/OpenMTP/Android File Transfer on macOS, or your file manager on Linux/Windows).
3. Switch back to **Net** in **Settings → USB** whenever you want USB SSH (`192.168.7.2`) again.

### Bluetooth Audio
- Open **Settings → Bluetooth** to pair Bluetooth headphones or speakers (`bluez-alsa` routes A2DP audio automatically).

---

## 2. Installing Optional Software & Updating Packages

`n72-linux` uses Alpine Linux's `apk` package manager backed by [`n72-linux.github.io/packages/v3.24`](https://n72-linux.github.io/packages/v3.24). Connect via Wi-Fi (or share internet over USB) and run inside SSH:

```sh
# Refresh package index & upgrade installed packages
apk update && apk upgrade

# If n72-ui was upgraded, restart the launcher:
rc-service n72-ui restart
```

Install optional subsystems anytime with `apk add`:

```sh
# RetroArch + GPL libretro cores (NES, GB/GBC, GBA, PS1)
apk add n72-retro

# Native ARMv6 touchHLE runtime (legacy iPhone OS games/apps)
apk add n72-touchhle
```

See [Packages & Individual Updates](packages-and-updates.md) for the full list of `n72-*` packages and how to upgrade individual components.

---

## 3. Media (Music, Videos, Pictures)

Copy media files (over **MTP**, `scp`, or `rsync`) into root's standard folders:

- **Music:** `/root/Music/` — open in **Music** (supports hardware MP3/AAC/ALAC via AMC or software decode)
- **Videos:** `/root/Videos/` — open in **Videos** (`n72-player` uses hardware H.264/MPVD decode + KMS overlay; a `Demo.mp4` sample is pre-linked)
- **Pictures & other files:** `/root/Pictures/` or anywhere under `/root/` — browse in **Files**

---

## 4. Retro Games (`n72-retro`)

After running `apk add n72-retro`:

1. Place your ROMs under **`/root/retro/games/`** (or **`/root/Games/`**), e.g., `/root/retro/games/gba/`, `/root/retro/games/gb/`, `/root/retro/games/nes/`, `/root/retro/games/psx/`.
2. Open **Games** in `n72-ui` and tap any ROM to launch.

### Public GPL Cores Included in `n72-retro`
| System | Extensions | Bundled Core |
|---|---|---|
| NES / Famicom | `.nes`, `.fds`, `.unf`, `.unif` | `quicknes` |
| Game Boy / Color | `.gb`, `.gbc`, `.dmg` | `gambatte` |
| Game Boy Advance | `.gba` | `gpsp` |
| PlayStation 1 | `.cue`, `.chd`, `.pbp`, `.m3u`, `.ccd`, `.iso` | `pcsx_rearmed` |

> **Non-commercial cores (`snes9x2002`, `snes9x2005`, `picodrive`, `mame2003_plus`):** Because of upstream non-commercial/source licences, these cores are omitted from the public `n72-retro` APK. If you build them locally from [`n72-linux/n72-retro`](https://github.com/n72-linux/n72-retro), copy the resulting `*_libretro.so` files into **`/root/retro/cores/`** — `n72-retro-launch` will pick them up automatically (with `snes9x2002` as the default SNES core).

---

## 5. Legacy iPhone OS Apps (`n72-touchhle`)

After running `apk add n72-touchhle`:

- **Easiest way (from `.ipa` on-device):**
  1. Copy a `.ipa` file anywhere onto `/root/` (e.g., via MTP).
  2. Open **Files**, tap the `.ipa`, and tap **Install to touchHLE**.
  3. The launcher extracts the app bundle into `/root/touchhle/touchHLE_apps/` and adds an icon tile to **Games / Home**.
- **Manual `.app` / `.ipa` install:**
  1. Copy `.app` bundles (or `.ipa` archives) into **`/root/touchhle/touchHLE_apps/`**.
  2. Run **`/usr/sbin/n72-ios-tiles`** (or trigger a tile refresh in **Settings → Apps**) to generate home-screen tiles.

App saves are stored in `/root/touchhle/touchHLE_sandbox/` and per-app logs in `/root/touchhle/<app>.log`.

---

## 6. Switching Between Linux and iOS

- **Return to iOS:** Reboot from **Settings → Reboot** (or `reboot` over SSH) and pick **iOS 4.2.1** in the **OS Picker** — or hold **`Vol -`** at power-on to bypass the picker and boot stock iOS immediately.
- **Change default boot OS:** On iOS open **Settings → OS Picker**, or edit `/kloader/boot.cfg` from iOS (see [Untethered OS Picker](os-picker.md)).

> **Storage Safety:** Never mount `/dev/nanddata` read-write from Linux — it holds the live iOS `/private/var` filesystem alongside `linux.img`. Only iOS (or `n72-img install` in Rescue Initramfs while HFS+ is mounted read-only) should touch `/dev/nanddata`.

If anything goes wrong with a boot or upgrade, see [Rescue Initramfs & DFU Recovery](recovery.md).
