"""Tests for n72-install firmware extraction, CPIO overlay, FIT packing, and CLI."""

from __future__ import annotations

import gzip
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from n72_installer import cli, cpio, extract, release  # noqa: E402

WORKSPACE = Path(__file__).resolve().parents[3]
OFFLINE_DUMP = WORKSPACE / "local" / "ios-dump"
REF_FW = WORKSPACE / "local" / "firmware"


class InstallerTests(unittest.TestCase):
    def test_build_newc_cpio_and_concat_gzip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            base_cpio = cpio.build_newc_cpio([cpio.CpioEntry.file("etc/hello.txt", b"world\n", 0o644)])
            self.assertTrue(base_cpio.startswith(b"070701"))
            self.assertIn(b"TRAILER!!!", base_cpio)

            base_gz = tmp_path / "base.cpio.gz"
            base_gz.write_bytes(gzip.compress(base_cpio, mtime=0))
            out_gz = tmp_path / "combined.cpio.gz"

            overlay = [cpio.CpioEntry.file("lib/firmware/test.bin", b"\x01\x02\x03\x04", 0o644)]
            total = cpio.append_overlay_to_initramfs(base_gz, overlay, out_gz)
            self.assertEqual(total, out_gz.stat().st_size)

            decompressed = gzip.decompress(out_gz.read_bytes())
            self.assertIn(b"etc/hello.txt", decompressed)
            self.assertIn(b"lib/firmware/test.bin", decompressed)

            # BSD/GNU cpio stops at the first TRAILER!!!, whereas the Linux kernel
            # initramfs loader consumes consecutive newc archives; test each member with cpio
            if shutil.which("cpio"):
                overlay_only = cpio.build_newc_cpio(overlay)
                for archive, rel, expected in (
                    (base_cpio, Path("etc/hello.txt"), b"world\n"),
                    (overlay_only, Path("lib/firmware/test.bin"), b"\x01\x02\x03\x04"),
                ):
                    extract_dir = tmp_path / f"ext-{rel.name}"
                    extract_dir.mkdir()
                    proc = subprocess.run(["cpio", "-idmu", "--quiet"], input=archive, cwd=extract_dir, check=False)
                    self.assertEqual(proc.returncode, 0)
                    self.assertEqual((extract_dir / rel).read_bytes(), expected)

    def test_bt_patch_parser_finds_single_match(self) -> None:
        hdr = b"\x4c\xfc\x08\x00\x00\x00\x00TEST"
        p1 = hdr * 4 + bytes.fromhex("4efc04ffffffff")
        hdr2 = b"\x4c\xfc\x0f\x00\x00\x00\x00Olympic N72"
        p2 = hdr2 * 4 + bytes.fromhex("4efc04ffffffff")
        blob = b"\x00" * 16 + p1 + b"\xff" * 8 + p2 + b"\x00"
        self.assertEqual(extract.extract_bt_patch(blob), p2)

    def test_cli_install_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            prep = tmp_path / "prep"
            prep.mkdir()
            (prep / "fitImage").write_bytes(b"fit")
            picker = tmp_path / "picker.bin"
            picker.write_bytes(b"\x00" * 1024)
            ks = tmp_path / "kern_sploit.bin"
            ks.write_bytes(b"\x00" * 1024)
            ub = tmp_path / "u-boot.bin"
            ub.write_bytes(b"\x00" * 1024)

            rc = cli.main([
                "install",
                "--prepared", str(prep),
                "--picker", str(picker),
                "--kern-sploit", str(ks),
                "--uboot", str(ub),
                "--dry-run",
            ])
            self.assertEqual(rc, 0)

    @unittest.skipUnless(OFFLINE_DUMP.is_dir(), "local/ios-dump not present (private dump)")
    def test_offline_extract_and_prepare(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            fw_out = tmp_path / "fw"
            manifest = extract.extract_from_offline_dump(OFFLINE_DUMP, fw_out)
            self.assertEqual(len(manifest), 20)
            self.assertEqual(manifest["apple-mbx/vgp.bin"], extract.MBX_VGP_SHA)
            self.assertEqual(manifest["apple/z2-n72.bin"], extract.Z2_FW_SHA)
            self.assertGreater((fw_out / "brcm" / "BCM.apple,n72.hcd").stat().st_size, 10000)
            if (REF_FW / "apple-mbx" / "vgp.bin").is_file():
                self.assertEqual(
                    (fw_out / "apple-mbx" / "vgp.bin").read_bytes(),
                    (REF_FW / "apple-mbx" / "vgp.bin").read_bytes(),
                )
            if (REF_FW / "s5l8720-fmss").is_dir():
                for seq_name in extract.FMSS_SEQS:
                    got = hashlib.sha256((fw_out / "s5l8720-fmss" / seq_name).read_bytes()).hexdigest()
                    ref = hashlib.sha256((REF_FW / "s5l8720-fmss" / seq_name).read_bytes()).hexdigest()
                    self.assertEqual(got, ref)

            zimage = WORKSPACE / "build" / "linux" / "arch" / "arm" / "boot" / "zImage"
            dtb = WORKSPACE / "build" / "linux" / "arch" / "arm" / "boot" / "dts" / "samsung" / "s5l8720-n72.dtb"
            initramfs = WORKSPACE / "build" / "alpine" / "initramfs-base.cpio.gz"
            if zimage.is_file() and dtb.is_file() and initramfs.is_file():
                prep_out = tmp_path / "prep"
                rc = cli.main([
                    "prepare",
                    "--firmware", str(fw_out),
                    "--workspace", str(WORKSPACE),
                    "--out", str(prep_out),
                ])
                self.assertEqual(rc, 0)
                self.assertLess((prep_out / "fitImage").stat().st_size, 16 * 1024 * 1024)

    def test_download_release_verifies_checksums_and_unpacks(self) -> None:
        import io
        import tarfile

        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            srv = tmp_path / "srv"
            srv.mkdir()

            bundle_tgz = srv / "N72Boot.bundle.tar.gz"
            with tarfile.open(bundle_tgz, "w:gz") as tf:
                for rel, payload in (
                    ("N72Boot.bundle/Info.plist", b"plist"),
                    ("entry.plist", b"entry"),
                    ("N72Boot.png", b"png"),
                ):
                    ti = tarfile.TarInfo(rel)
                    ti.size = len(payload)
                    tf.addfile(ti, io.BytesIO(payload))

            picker_bytes = b"picker-payload"
            (srv / "picker.bin").write_bytes(picker_bytes)

            sums = (
                f"{hashlib.sha256(picker_bytes).hexdigest()}  picker.bin\n"
                f"{hashlib.sha256(bundle_tgz.read_bytes()).hexdigest()}  N72Boot.bundle.tar.gz\n"
            )
            (srv / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")

            out = tmp_path / "dl"
            rc = cli.main([
                "download",
                "--release", "v1.0.0",
                "--base-url", srv.as_uri(),
                "--out", str(out),
            ])
            self.assertEqual(rc, 0)
            self.assertEqual((out / "picker.bin").read_bytes(), picker_bytes)
            self.assertEqual((out / "N72Boot.bundle" / "Info.plist").read_bytes(), b"plist")
            self.assertTrue((out / "entry.plist").is_file())
            self.assertTrue((out / "N72Boot.png").is_file())

            # Corrupt server asset must fail checksum verification and clean up .part
            (srv / "picker.bin").write_bytes(b"corrupted")
            out2 = tmp_path / "dl2"
            with self.assertRaises(ValueError):
                release.download_release("v1.0.0", out2, base_url=srv.as_uri())
            self.assertFalse((out2 / "picker.bin").exists())
            self.assertFalse((out2 / "picker.bin.part").exists())

            # Path traversal in SHA256SUMS must be rejected
            with self.assertRaises(ValueError):
                release.parse_sha256sums(f"{'0' * 64}  ../evil.bin\n")

    def test_cli_prepare_and_install_with_release_dir_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            fw = tmp_path / "fw"
            fw.mkdir()
            (fw / "test.bin").write_bytes(b"fw")

            rdir = tmp_path / "rel"
            rdir.mkdir()
            (rdir / "zImage").write_bytes(b"zimg")
            (rdir / "s5l8720-n72.dtb").write_bytes(b"dtb")
            (rdir / "initramfs-base.cpio.gz").write_bytes(
                gzip.compress(cpio.build_newc_cpio([cpio.CpioEntry.file("init", b"#!/bin/sh\n", 0o755)]), mtime=0)
            )
            (rdir / "picker.bin").write_bytes(b"\x00" * 1024)
            (rdir / "kern_sploit.bin").write_bytes(b"\x00" * 1024)
            (rdir / "u-boot.bin").write_bytes(b"\x00" * 1024)
            (rdir / "N72Boot.bundle").mkdir()

            prep = tmp_path / "prep"
            self.assertEqual(cli.main([
                "prepare",
                "--firmware", str(fw),
                "--release-dir", str(rdir),
                "--out", str(prep),
                "--dry-run",
            ]), 0)
            (prep / "fitImage").write_bytes(b"fit")
            self.assertEqual(cli.main([
                "install",
                "--prepared", str(prep),
                "--release-dir", str(rdir),
                "--dry-run",
            ]), 0)


if __name__ == "__main__":
    unittest.main()
