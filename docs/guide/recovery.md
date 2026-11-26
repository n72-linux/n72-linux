# Rescue Initramfs & DFU Recovery

## 1. Built-in Rescue Shell (`ramroot`)

`n72-alpine/initramfs/init` boots into a RAM-only rescue environment whenever:
- `ramroot` is passed on the Linux kernel command line, or
- `/private/var/linux.img` is missing or fails to mount cleanly.

Rescue mode exposes:
- USB Ethernet gadget (`usb0` at **`192.168.7.2`**) with Dropbear SSH and `telnetd` (only the ext4 rootfs gates `n72-telnet` behind `n72-debug`)
- `/usr/bin/n72-img` (`attach [-w]`, `install [-f]`, `info`) to inspect `/private/var/linux.img` or stream a fresh `linux-root-alpine*.strm.gz` into `/dev/nandlinux` (`/private/var/linux.img` is preallocated on iOS via `n72-mkimg`)
- `/usr/sbin/n72-kexec` to kexec into a new kernel without rebooting through iOS

## 2. Skip Launcher (`noui`)

Pass `noui` in kernel `bootargs` to boot into OpenRC + networking without starting `/usr/bin/n72-ui`.

## 3. Temporary DFU Boot (U-Boot)

U-Boot's default `CONFIG_BOOTCOMMAND` checks `iminfo 0x09000000` (populated by `n72-picker` from `/kloader/fitImage` for untethered boots). If no FIT image is present in RAM, it automatically enters **DFU mode** (`dfu 0 ram 0`, USB VID `0x05ac`, PID `0xff00`, download limit `16 MiB`) and runs `bootm 0x09000000` after upload:

```sh
dfu-util -d 05ac:ff00 -a 0 -D build/alpine/n72-alpine.itb -R
```

## 4. Stock iOS Fallback & Hard Recovery

- Holding **`Vol -`** at cold boot tells `n72-picker` to hand execution back to `/sbin/punchd.real`, booting iOS 4.2.1 cleanly.
- If iOS will not boot due to a broken `/kloader` or `/sbin/n72-picker`, enter Apple DFU (`Power + Home` 10 s, release `Power`, hold `Home`) and boot an SSH ramdisk (e.g. Legacy iOS Kit `restore.sh --sshrd`):

```sh
mount_hfs /dev/disk0s1 /mnt1
mv /mnt1/sbin/n72-picker /mnt1/sbin/n72-picker.off
umount /mnt1
reboot_bak
```

When `/sbin/n72-picker` is absent, `/usr/lib/kern_sploit` unconditionally continues into stock iOS 4.2.1.
