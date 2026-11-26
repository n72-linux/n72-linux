"""Command-line entry point for n72-install."""

from __future__ import annotations

import argparse
from pathlib import Path

from .cpio import CpioEntry, append_overlay_to_initramfs, entries_from_directory
from .device import IosDevice, install_boot_stack, maybe_iproxy, uninstall_boot_stack, update_boot_images
from .extract import extract_from_live_device, extract_from_offline_dump
from .fit import build_fit_image


def cmd_extract(args: argparse.Namespace) -> int:
    out = Path(args.out)
    kc = Path(args.kernelcache) if args.kernelcache else None
    if args.offline_dump:
        manifest = extract_from_offline_dump(Path(args.offline_dump), out, kernelcache_override=kc)
    else:
        with maybe_iproxy(args.usb, args.port):
            dev = IosDevice(host=args.host, port=args.port)
            manifest = extract_from_live_device(
                dev.read_file,
                dev.run,
                out,
                kernelcache_path=kc,
                kc_iv=args.kc_iv,
                kc_key=args.kc_key,
            )
    print(f"Extracted and verified {len(manifest)} firmware files into {out}")
    return 0


def cmd_prepare(args: argparse.Namespace) -> int:
    fw_dir = Path(args.firmware)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ws = Path(args.workspace).resolve() if args.workspace else Path(__file__).resolve().parents[3]

    zimage = Path(args.zimage) if args.zimage else ws / "build" / "linux" / "arch" / "arm" / "boot" / "zImage"
    dtb = Path(args.dtb) if args.dtb else ws / "build" / "linux" / "arch" / "arm" / "boot" / "dts" / "samsung" / "s5l8720-n72.dtb"
    base_initramfs = Path(args.initramfs) if args.initramfs else ws / "build" / "alpine" / "initramfs-base.cpio.gz"

    entries = entries_from_directory(fw_dir, "lib/firmware")
    if args.ssh_pubkey:
        entries.append(CpioEntry.file("root/.ssh/authorized_keys", Path(args.ssh_pubkey).read_bytes(), mode=0o600))
    if args.dropbear_key:
        entries.append(CpioEntry.file("etc/dropbear/dropbear_ed25519_host_key", Path(args.dropbear_key).read_bytes(), mode=0o600))
    if args.wifi_ssid:
        psk = args.wifi_psk or ""
        wpa = f'ctrl_interface=/var/run/wpa_supplicant\nupdate_config=1\nnetwork={{\n\tssid="{args.wifi_ssid}"\n\tpsk="{psk}"\n}}\n'
        entries.append(CpioEntry.file("etc/wpa_supplicant/wpa_supplicant.conf", wpa.encode("utf-8"), mode=0o600))

    initramfs_out = out / "initramfs-n72.cpio.gz"
    append_overlay_to_initramfs(base_initramfs, entries, initramfs_out)

    fit_out = out / "fitImage"
    if not args.dry_run:
        size = build_fit_image(zimage, dtb, initramfs_out, fit_out, workspace_root=ws)
        print(f"Prepared {fit_out} ({size} bytes)")
    else:
        print(f"[dry-run] Would pack {zimage}, {dtb}, {initramfs_out} -> {fit_out}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve() if args.workspace else Path(__file__).resolve().parents[3]
    ldr = ws / "n72-uboot-loader"
    picker = Path(args.picker) if args.picker else ldr / "picker" / "picker.bin"
    kern_sploit = Path(args.kern_sploit) if args.kern_sploit else ldr / "kern_sploit" / "kern_sploit.bin"
    uboot = Path(args.uboot) if args.uboot else ws / "build" / "u-boot" / "u-boot.bin"
    prefs = Path(args.prefs) if args.prefs else ldr / "prefs" / "N72Boot.bundle"
    mkimg = Path(args.mkimg) if args.mkimg else ldr / "mkimg" / "n72-mkimg"

    with maybe_iproxy(args.usb and not args.dry_run, args.port):
        dev = IosDevice(host=args.host, port=args.port, dry_run=args.dry_run)
        install_boot_stack(
            dev,
            Path(args.prepared),
            picker,
            kern_sploit,
            uboot,
            prefs_bundle=prefs if prefs.is_dir() else None,
            mkimg_bin=mkimg if mkimg.is_file() else None,
            img_mib=args.img_mib,
            default_os=args.default_os,
            timeout=args.timeout,
        )
    print("Install sequence completed." + (" (dry-run)" if args.dry_run else ""))
    return 0


def cmd_update_boot(args: argparse.Namespace) -> int:
    with maybe_iproxy(args.usb and not args.dry_run, args.port):
        dev = IosDevice(host=args.host, port=args.port, dry_run=args.dry_run)
        update_boot_images(
            dev,
            Path(args.uboot) if args.uboot else None,
            Path(args.fit) if args.fit else None,
        )
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    with maybe_iproxy(args.usb and not args.dry_run, args.port):
        dev = IosDevice(host=args.host, port=args.port, dry_run=args.dry_run)
        uninstall_boot_stack(dev, remove_image=args.remove_image)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="n72-install", description="n72-linux firmware extractor & installer")
    sub = p.add_subparsers(dest="cmd", required=True)

    pe = sub.add_parser("extract", help="Extract & verify N72 firmware blobs from iOS 4.2.1")
    pe.add_argument("--offline-dump", help="Extract from pre-pulled ios-dump directory")
    pe.add_argument("--kernelcache", help="Path to kernelcache.dec (or encrypted .img3 with --kc-iv/--kc-key)")
    pe.add_argument("--kc-iv", help="Img3 AES-256-CBC IV hex")
    pe.add_argument("--kc-key", help="Img3 AES-256-CBC key hex")
    pe.add_argument("--host", default="127.0.0.1")
    pe.add_argument("--port", type=int, default=2222)
    pe.add_argument("--usb", action="store_true", help="Launch iproxy for USB SSH")
    pe.add_argument("--out", required=True, help="Output directory (e.g. local/firmware)")
    pe.set_defaults(func=cmd_extract)

    pp = sub.add_parser("prepare", help="Combine initramfs-base + local firmware into fitImage")
    pp.add_argument("--firmware", required=True)
    pp.add_argument("--workspace")
    pp.add_argument("--zimage")
    pp.add_argument("--dtb")
    pp.add_argument("--initramfs")
    pp.add_argument("--ssh-pubkey")
    pp.add_argument("--dropbear-key")
    pp.add_argument("--wifi-ssid")
    pp.add_argument("--wifi-psk")
    pp.add_argument("--dry-run", action="store_true")
    pp.add_argument("--out", required=True)
    pp.set_defaults(func=cmd_prepare)

    pi = sub.add_parser("install", help="Install OS picker, kern_sploit, U-Boot, and fitImage over SSH")
    pi.add_argument("--prepared", required=True)
    pi.add_argument("--workspace")
    pi.add_argument("--picker")
    pi.add_argument("--kern-sploit")
    pi.add_argument("--uboot")
    pi.add_argument("--prefs")
    pi.add_argument("--mkimg")
    pi.add_argument("--img-mib", type=int, default=2048)
    pi.add_argument("--default-os", choices=("ios", "linux"), default="ios")
    pi.add_argument("--timeout", type=int, default=5)
    pi.add_argument("--host", default="127.0.0.1")
    pi.add_argument("--port", type=int, default=2222)
    pi.add_argument("--usb", action="store_true")
    pi.add_argument("--dry-run", action="store_true")
    pi.set_defaults(func=cmd_install)

    pu = sub.add_parser("update-boot", help="Update /kloader/u-boot.bin and/or /kloader/fitImage")
    pu.add_argument("--uboot")
    pu.add_argument("--fit")
    pu.add_argument("--host", default="127.0.0.1")
    pu.add_argument("--port", type=int, default=2222)
    pu.add_argument("--usb", action="store_true")
    pu.add_argument("--dry-run", action="store_true")
    pu.set_defaults(func=cmd_update_boot)

    px = sub.add_parser("uninstall", help="Restore stock iOS boot cleanly")
    px.add_argument("--remove-image", action="store_true", help="Also remove /private/var/linux.img")
    px.add_argument("--host", default="127.0.0.1")
    px.add_argument("--port", type=int, default=2222)
    px.add_argument("--usb", action="store_true")
    px.add_argument("--dry-run", action="store_true")
    px.set_defaults(func=cmd_uninstall)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
