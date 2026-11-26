"""FIT image assembly wrapper for n72-alpine.itb / fitImage."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

U_BOOT_DFU_LIMIT = 16 * 1024 * 1024

ITS_TEMPLATE = """/dts-v1/;

/ {
    description = "Linux kernel + FDT for iPod touch (2nd generation) (N72, S5L8720)";
    #address-cells = <1>;

    images {
        kernel {
            description = "Linux kernel";
            data = /incbin/("zImage-n72");
            type = "kernel";
            arch = "arm";
            os = "linux";
            compression = "none";
            load = <0x08000000>;
            entry = <0x08000000>;
            hash {
                algo = "crc32";
            };
        };

        fdt {
            description = "Flattened Device Tree blob";
            data = /incbin/("s5l8720-n72.dtb");
            type = "flat_dt";
            arch = "arm";
            compression = "none";
            hash {
                algo = "crc32";
            };
        };

        ramdisk {
            description = "Gzipped Initramfs";
            data = /incbin/("initramfs-n72.cpio.gz");
            type = "ramdisk";
            arch = "arm";
            os = "linux";
            hash {
                algo = "crc32";
            };
        };
    };

    configurations {
        default = "conf-1";
        conf-1 {
            description = "Boot Linux kernel with FDT and initramfs";
            kernel = "kernel";
            fdt = "fdt";
            ramdisk = "ramdisk";
        };
    };
};
"""


def find_tool(name: str, extra_dirs: list[Path]) -> str:
    """Locate *name* on PATH or in *extra_dirs*."""
    found = shutil.which(name)
    if found:
        return found
    for d in extra_dirs:
        cand = d / name
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    raise FileNotFoundError(f"Required host tool not found: {name}")


def build_fit_image(
    zimage: Path,
    dtb: Path,
    initramfs_gz: Path,
    out_itb: Path,
    workspace_root: Path | None = None,
) -> int:
    """Pack *zimage*, *dtb*, and *initramfs_gz* into FIT image *out_itb*."""
    extra_mkimage = []
    extra_dtc = []
    if workspace_root is not None:
        extra_mkimage.append(workspace_root / "build" / "u-boot" / "tools")
        extra_dtc.append(workspace_root / "build" / "linux" / "scripts" / "dtc")
    mkimage = find_tool("mkimage", extra_mkimage)
    dtc = find_tool("dtc", extra_dtc)

    env = os.environ.copy()
    env["PATH"] = f"{Path(dtc).parent}:{env.get('PATH', '')}"

    out_itb.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="n72-fit-") as td:
        d = Path(td)
        shutil.copy2(zimage, d / "zImage-n72")
        shutil.copy2(dtb, d / "s5l8720-n72.dtb")
        shutil.copy2(initramfs_gz, d / "initramfs-n72.cpio.gz")
        (d / "kernel_fdt_n72.its").write_text(ITS_TEMPLATE, encoding="utf-8")
        res = subprocess.run(
            [mkimage, "-f", "kernel_fdt_n72.its", str(out_itb.resolve())],
            cwd=d,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"mkimage failed: {res.stderr or res.stdout}")
    size = out_itb.stat().st_size
    if size >= U_BOOT_DFU_LIMIT:
        raise RuntimeError(f"FIT image {out_itb} ({size} bytes) exceeds 16 MiB DFU limit")
    return size
