# Installation Guide (`n72-install`)

This guide walks through setting up an **untethered dual-boot** of **Alpine Linux** alongside **iOS 4.2.1** on your **iPod touch 2nd generation (MC model, `N72AP`)**. Your existing iOS installation and data stay intact, and you can choose which OS to boot on power-on (or hold **`Vol -`** at boot to jump straight into iOS).

> **Zero Proprietary Blobs Policy:** `n72-linux` never distributes Apple or Broadcom firmware, private keys, or non-commercial emulator cores. `n72-install` extracts the required firmware blobs directly from your own iPod on your computer and packs your boot image locally.

---

## What You Need

1. **iPod touch 2nd generation (MC model, `N72AP`, S5L8720)** running **jailbroken iOS 4.2.1** with:
   - **OpenSSH** installed on iOS (reachable over Wi-Fi or USB).
   - **~2.1 GiB free space** on `/private/var` for the default `2048 MiB` `linux.img` disk image.
   - **PreferenceLoader** (optional, for toggling the default OS from iOS **Settings → OS Picker**).
2. **A macOS or Linux computer** and a 30-pin USB cable with:
   - `python3` (3.10+), `ssh`, `gzip`
   - `mkimage` and `dtc` (for packing `fitImage`)
   - `iproxy` (from `usbmuxd`, for `--usb` USB SSH tunneling)
   - `openssl` (only needed if you pass `--kc-iv` / `--kc-key` to decrypt an Img3 `kernelcache`)

   Install host tools:

   ```sh
   # macOS (Homebrew)
   brew install u-boot-tools dtc libusbmuxd

   # Debian / Ubuntu
   sudo apt install u-boot-tools device-tree-compiler libusbmuxd-tools
   ```

3. **A decrypted iOS 4.2.1 `kernelcache`** for `N72AP`, if your device's `/System/Library/Caches/com.apple.kernelcaches/kernelcache` is an encrypted Img3 file (pass `--kernelcache path/to/kernelcache.dec`, or pass `--kc-iv <hex> --kc-key <hex>` alongside an encrypted Img3).

---

## Step 1 — Clone `n72-linux` & Download the Release Assets

`n72-install` is pure Python with no third-party dependencies. Clone the repository and download the verified firmware-free release assets (`v1.0.0`):

```sh
git clone https://github.com/n72-linux/n72-linux.git
cd n72-linux

./installer/n72-install download --release v1.0.0 --out local/release
```

*(Downloads and SHA-256 checks `zImage`, `s5l8720-n72.dtb`, `u-boot.bin`, `initramfs-base.cpio.gz`, `linux-root-alpine-base.strm.gz`, `picker.bin`, `kern_sploit.bin`, `n72-mkimg`, `N72Boot.bundle.tar.gz`, and `SHA256SUMS.txt`.)*

---

## Step 2 — Extract Firmware From Your iPod

Plug your iPod into USB (while booted into jailbroken iOS 4.2.1) and run:

```sh
./installer/n72-install extract \
    --usb \
    --kernelcache path/to/kernelcache.dec \
    --out local/firmware
```

<details>
<summary>Alternative ways to extract (Wi-Fi SSH, encrypted Img3, or offline dump)</summary>

- **Over Wi-Fi** (replace with your iPod's iOS IP address):

  ```sh
  ./installer/n72-install extract --host 192.168.1.50 --port 22 \
      --kernelcache path/to/kernelcache.dec \
      --out local/firmware
  ```

- **With Img3 AES keys instead of a pre-decrypted kernelcache:**

  ```sh
  ./installer/n72-install extract --usb \
      --kc-iv <IV_HEX> --kc-key <KEY_HEX> \
      --out local/firmware
  ```

- **From an already-pulled `ios-dump` folder:**

  ```sh
  ./installer/n72-install extract --offline-dump local/ios-dump --out local/firmware
  ```

</details>

This verifies and saves the 20 required firmware blobs into `local/firmware/`:
- `s5l8720-fmss/{read,program,erase,readid,reset,readbl}.seq` (NAND sequencer programs)
- `apple/amc-*.bin` (8 AMC audio codec images)
- `apple-mbx/vgp.bin` (PowerVR MBX Lite VGP vertex microcode)
- `apple/z2-n72.bin` & `apple/z2-n72-cal.bin` (Zephyr2 multitouch firmware + calibration)
- `brcm/brcmfmac4325-sdio.{bin,txt}` & `brcm/BCM.apple,n72.hcd` (BCM4325 Wi-Fi & Bluetooth firmware)

---

## Step 3 — Build Your Personalized Boot Image (`fitImage`)

Combine `initramfs-base.cpio.gz` with your extracted firmware and SSH public key (plus optional Wi-Fi credentials so Linux joins your network automatically on first boot):

```sh
./installer/n72-install prepare \
    --firmware local/firmware \
    --release-dir local/release \
    --ssh-pubkey ~/.ssh/id_ed25519.pub \
    --wifi-ssid "YourNetworkName" \
    --wifi-psk "YourWifiPassword" \
    --out local/prepared
```

- Omit `--wifi-ssid` / `--wifi-psk` if you prefer to configure Wi-Fi later in the Linux touchscreen UI (**Settings → Wi-Fi**).
- If you compiled `zImage`, `s5l8720-n72.dtb`, and `initramfs-base.cpio.gz` from source in `build/`, omit `--release-dir`.

---

## Step 4 — Install the Dual-Boot Stack on iOS

With your iPod still connected over USB in jailbroken iOS:

```sh
./installer/n72-install install \
    --usb \
    --release-dir local/release \
    --prepared local/prepared
```

Useful options:
- `--default-os linux` (default: `ios`) — choose which OS boots automatically when the picker countdown ends.
- `--timeout 5` — countdown in seconds (`0` disables auto-boot).
- `--img-mib 2048` — size of `/private/var/linux.img` on iOS.

This installs:
- `/sbin/n72-picker` (interactive framebuffer OS Picker, verified `< 131072` bytes)
- `/usr/lib/kern_sploit` (backs up original to `/usr/lib/kern_sploit.bak`)
- `/Library/PreferenceBundles/N72Boot.bundle` (**Settings → OS Picker** on iOS)
- `/kloader/u-boot.bin`, `/kloader/fitImage`, and `/kloader/boot.cfg`
- Fresh preallocated `/private/var/linux.img` (`2048 MiB` by default, untouched until Step 5)

---

## Step 5 — Flash Alpine Linux on First Boot (Rescue Mode)

1. **Reboot your iPod.**
2. On the **OS Picker** screen, highlight **Linux** with `Vol +` / `Vol -` and press **`Home`** or **`Power`**.
3. Because `/private/var/linux.img` is not formatted yet, the iPod automatically enters **Rescue Initramfs** and brings up **USB Ethernet (`usb0`) at `192.168.7.2`** (SSH key login + USB telnet fallback).
4. **Configure the host USB network interface (`192.168.7.1`):**
   - Look for the new `iPod touch 2G (N72)` / CDC Ethernet adapter on your computer and assign `192.168.7.1`, subnet mask `255.255.255.0`:
     ```sh
     # macOS (replace enX with the interface shown by `ifconfig`)
     sudo ifconfig enX 192.168.7.1 netmask 255.255.255.0 up

     # Linux (replace ethX/enp... with the interface shown by `ip link`)
     sudo ip addr add 192.168.7.1/24 dev ethX
     sudo ip link set ethX up
     ```
   - Verify connectivity with `ssh root@192.168.7.2 echo ok` (make sure your SSH agent or `-i ~/.ssh/id_ed25519` uses the public key passed in Step 3).

5. **Stream the Alpine rootfs into `/private/var/linux.img`:**

   *(This mounts `/dev/nanddata` **read-only**, verifies the freshly preallocated blocks, writes `linux-root-alpine-base.strm.gz` into `/dev/nandlinux`, stamps the image, and unmounts `/mnt/data` cleanly. Add `-f` to `n72-img install` only if re-flashing an already installed image.)*

   ```sh
   gzip -dc local/release/linux-root-alpine-base.strm.gz | \
     ssh root@192.168.7.2 '
       mkdir -p /mnt/data
       mount -t hfsplus -o ro,force /dev/nanddata /mnt/data || exit 1
       n72-img install /mnt/data/linux.img
       rc=$?
       umount /mnt/data 2>/dev/null || true
       exit $rc
     '
   ```

6. **Copy your personalized firmware, SSH key, and Wi-Fi config into the new rootfs, then reboot:**

   ```sh
   ssh root@192.168.7.2 '
     set -e
     mkdir -p /newroot
     mount -t ext4 -o noatime,commit=15 /dev/nandlinux /newroot
     mkdir -p /newroot/lib/firmware /newroot/root/.ssh /newroot/etc/dropbear /newroot/etc/wpa_supplicant
     cp -a /lib/firmware/. /newroot/lib/firmware/
     [ -f /root/.ssh/authorized_keys ] && install -m 0600 /root/.ssh/authorized_keys /newroot/root/.ssh/authorized_keys
     [ -f /etc/dropbear/dropbear_ed25519_host_key ] && install -m 0600 /etc/dropbear/dropbear_ed25519_host_key /newroot/etc/dropbear/dropbear_ed25519_host_key
     [ -f /etc/wpa_supplicant/wpa_supplicant.conf ] && install -m 0600 /etc/wpa_supplicant/wpa_supplicant.conf /newroot/etc/wpa_supplicant/wpa_supplicant.conf
     sync
     umount /newroot
     reboot
   '
   ```

---

## Step 6 — Boot Into Alpine Linux

Select **Linux** in the **OS Picker** after reboot. Within ~10–15 seconds, the touch launcher (`n72-ui`) appears on screen.

Continue with the **[First-Boot & Usage Guide](getting-started.md)** to set up Wi-Fi/MTP transfers, install RetroArch and touchHLE, and load media or games.

---

## Updating & Uninstalling

- **Update Alpine userspace packages:** Over Wi-Fi or USB SSH inside Linux, run `apk update && apk upgrade` (see [Packages & Individual Updates](packages-and-updates.md)).
- **Update kernel / `fitImage` / `u-boot.bin`:** Boot to iOS (or hold `Vol -`) and run `./installer/n72-install update-boot --usb --fit local/prepared/fitImage`.
- **Restore stock iOS boot cleanly** (keeps your iOS data untouched):
  ```sh
  # Remove dual-boot hook only (keep linux.img):
  ./installer/n72-install uninstall --usb

  # Also delete /private/var/linux.img to reclaim 2 GiB:
  ./installer/n72-install uninstall --usb --remove-image
  ```
