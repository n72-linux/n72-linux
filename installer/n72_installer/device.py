"""Legacy iOS 4.2.1 SSH/SCP helpers and device install/update/uninstall flows."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

LEGACY_SSH_OPTS = [
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "LogLevel=ERROR",
    "-o", "HostKeyAlgorithms=+ssh-rsa",
    "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa",
    "-o", "KexAlgorithms=+diffie-hellman-group1-sha1,diffie-hellman-group14-sha1",
]


@contextmanager
def maybe_iproxy(use_usb: bool, port: int):
    """Launch iproxy *port* -> 22 for USB SSH when *use_usb* is True."""
    if not use_usb:
        yield
        return
    if not shutil.which("iproxy"):
        raise FileNotFoundError("iproxy not found on PATH (install libimobiledevice / usbmuxd)")
    proc = subprocess.Popen(["iproxy", str(port), "22"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.0)
        yield
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()


class IosDevice:
    """SSH transport against a jailbroken iPod touch 2G running iOS 4.2.1."""

    def __init__(self, host: str = "127.0.0.1", port: int = 2222, user: str = "root", dry_run: bool = False):
        self.host = host
        self.port = port
        self.user = user
        self.dry_run = dry_run

    def run(self, cmd: str, input_bytes: bytes | None = None) -> bytes:
        full = ["ssh", *LEGACY_SSH_OPTS, "-p", str(self.port), f"{self.user}@{self.host}", cmd]
        if self.dry_run:
            print(f"[dry-run] {' '.join(full)}")
            return b""
        p = subprocess.run(full, input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if p.returncode != 0:
            raise RuntimeError(f"SSH command failed ({p.returncode}): {cmd}\n{p.stderr.decode(errors='replace')}")
        return p.stdout

    def read_file(self, remote_path: str) -> bytes:
        return self.run(f"cat {remote_path}")

    def upload_atomic(self, local_path: Path, remote_path: str, mode: str = "0755", verify: bool = True) -> None:
        data = local_path.read_bytes()
        tmp = f"{remote_path}.new"
        cmd = f"mkdir -p $(dirname {remote_path}) && cat > {tmp} && chmod {mode} {tmp} && mv {tmp} {remote_path}"
        if self.dry_run:
            print(f"[dry-run] upload {local_path} ({len(data)} B) -> {remote_path} ({mode})")
            return
        self.run(cmd, input_bytes=data)
        if verify:
            readback = self.read_file(remote_path)
            if hashlib.sha256(readback).hexdigest() != hashlib.sha256(data).hexdigest():
                raise RuntimeError(f"Readback hash mismatch for {remote_path}")


def install_boot_stack(
    dev: IosDevice,
    prepared_dir: Path,
    picker_bin: Path,
    kern_sploit_bin: Path,
    uboot_bin: Path,
    prefs_bundle: Path | None = None,
    mkimg_bin: Path | None = None,
    img_mib: int = 2048,
    default_os: str = "ios",
    timeout: int = 5,
) -> None:
    """Install picker, kern_sploit, Settings bundle, U-Boot, and FIT image atomically."""
    if picker_bin.stat().st_size >= 131072:
        raise ValueError(f"picker.bin exceeds 128 KiB cap ({picker_bin.stat().st_size} bytes)")
    itb = prepared_dir / "fitImage"
    if not itb.is_file():
        itb = prepared_dir / "n72-alpine.itb"
    if not itb.is_file():
        raise FileNotFoundError(f"Missing fitImage / n72-alpine.itb in {prepared_dir}")

    dev.upload_atomic(picker_bin, "/sbin/n72-picker", "0755")
    if not dev.dry_run:
        dev.run("if [ ! -f /usr/lib/kern_sploit.bak ] && [ -f /usr/lib/kern_sploit ]; then cp -p /usr/lib/kern_sploit /usr/lib/kern_sploit.bak; fi")
    dev.upload_atomic(kern_sploit_bin, "/usr/lib/kern_sploit", "0755")
    dev.upload_atomic(uboot_bin, "/kloader/u-boot.bin", "0644")
    dev.upload_atomic(itb, "/kloader/fitImage", "0644")

    cfg = f"# N72 OS Picker settings\ndefault={default_os}\ntimeout={timeout}\n"
    if dev.dry_run:
        print(f"[dry-run] write /kloader/boot.cfg (mobile:admin 0644)")
    else:
        dev.run("mkdir -p /kloader && cat > /kloader/boot.cfg && chown mobile:admin /kloader/boot.cfg && chmod 0644 /kloader/boot.cfg", input_bytes=cfg.encode())

    if prefs_bundle and prefs_bundle.is_dir():
        for name in ("N72Boot", "Info.plist", "N72Boot.plist", "N72Boot.png"):
            fp = prefs_bundle / name
            if fp.is_file():
                dev.upload_atomic(fp, f"/Library/PreferenceBundles/N72Boot.bundle/{name}", "0755" if name == "N72Boot" else "0644")
        parent = prefs_bundle.parent
        if (parent / "entry.plist").is_file():
            dev.upload_atomic(parent / "entry.plist", "/Library/PreferenceLoader/Preferences/N72Boot.plist", "0644")
        if (parent / "N72Boot.png").is_file():
            dev.upload_atomic(parent / "N72Boot.png", "/Library/PreferenceLoader/Preferences/N72Boot.png", "0644")
        elif (prefs_bundle / "N72Boot.png").is_file():
            dev.upload_atomic(prefs_bundle / "N72Boot.png", "/Library/PreferenceLoader/Preferences/N72Boot.png", "0644")

    if mkimg_bin and mkimg_bin.is_file():
        dev.upload_atomic(mkimg_bin, "/tmp/n72-mkimg", "0755")
        dev.run(f"if [ ! -f /private/var/linux.img ]; then /tmp/n72-mkimg /private/var/linux.img {img_mib}; fi")


def update_boot_images(dev: IosDevice, uboot_bin: Path | None, fit_image: Path | None) -> None:
    """Update /kloader/u-boot.bin and/or /kloader/fitImage in place."""
    if uboot_bin:
        dev.upload_atomic(uboot_bin, "/kloader/u-boot.bin", "0644")
    if fit_image:
        dev.upload_atomic(fit_image, "/kloader/fitImage", "0644")


def uninstall_boot_stack(dev: IosDevice, remove_image: bool = False) -> None:
    """Restore stock iOS boot path without affecting user iOS data."""
    cmds = [
        "rm -f /sbin/n72-picker",
        "if [ -f /usr/lib/kern_sploit.bak ]; then mv /usr/lib/kern_sploit.bak /usr/lib/kern_sploit && chmod 0755 /usr/lib/kern_sploit; fi",
        "rm -rf /kloader /Library/PreferenceBundles/N72Boot.bundle /Library/PreferenceLoader/Preferences/N72Boot.plist /Library/PreferenceLoader/Preferences/N72Boot.png",
    ]
    if remove_image:
        cmds.append("rm -f /private/var/linux.img")
    dev.run(" && ".join(cmds))
