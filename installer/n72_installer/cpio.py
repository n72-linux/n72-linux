"""Pure-Python newc CPIO archive builder and gzip initramfs overlay helper."""

from __future__ import annotations

import gzip
import os
import stat
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CpioEntry:
    """Single filesystem entry stored in a SVR4 newc CPIO archive."""

    path: str
    data: bytes = b""
    mode: int = stat.S_IFREG | 0o644
    uid: int = 0
    gid: int = 0
    mtime: int = 0

    @classmethod
    def directory(cls, path: str, mode: int = 0o755) -> "CpioEntry":
        return cls(path=path.strip("/"), data=b"", mode=stat.S_IFDIR | (mode & 0o7777))

    @classmethod
    def file(cls, path: str, data: bytes, mode: int = 0o644) -> "CpioEntry":
        return cls(path=path.strip("/"), data=data, mode=stat.S_IFREG | (mode & 0o7777))


def _pad4(n: int) -> bytes:
    rem = (-n) % 4
    return b"\x00" * rem


def build_newc_cpio(entries: list[CpioEntry]) -> bytes:
    """Serialize *entries* into an SVR4 newc (070701) CPIO archive."""
    out = bytearray()
    ino = 1
    seen_dirs: set[str] = {"."}

    # Ensure parent directories exist for every path cleanly.
    normalized: list[CpioEntry] = [CpioEntry.directory(".")]
    for e in entries:
        p = e.path.strip("/")
        if not p or p == ".":
            continue
        parts = p.split("/")
        for depth in range(1, len(parts)):
            parent = "/".join(parts[:depth])
            if parent not in seen_dirs:
                seen_dirs.add(parent)
                normalized.append(CpioEntry.directory(parent))
        if stat.S_ISDIR(e.mode):
            if p not in seen_dirs:
                seen_dirs.add(p)
                normalized.append(CpioEntry(path=p, data=b"", mode=e.mode, uid=e.uid, gid=e.gid, mtime=e.mtime))
        else:
            normalized.append(CpioEntry(path=p, data=e.data, mode=e.mode, uid=e.uid, gid=e.gid, mtime=e.mtime))

    for e in normalized:
        name_bytes = e.path.encode("utf-8") + b"\x00"
        nlink = 2 if stat.S_ISDIR(e.mode) else 1
        hdr = (
            f"070701"
            f"{ino:08x}"
            f"{e.mode:08x}"
            f"{e.uid:08x}"
            f"{e.gid:08x}"
            f"{nlink:08x}"
            f"{e.mtime:08x}"
            f"{len(e.data):08x}"
            f"{0:08x}{0:08x}{0:08x}{0:08x}"
            f"{len(name_bytes):08x}"
            f"{0:08x}"
        ).encode("ascii")
        assert len(hdr) == 110
        out += hdr + name_bytes + _pad4(110 + len(name_bytes))
        if e.data:
            out += e.data + _pad4(len(e.data))
        ino += 1

    trailer = b"TRAILER!!!\x00"
    hdr = (
        f"070701{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}"
        f"{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(trailer):08x}{0:08x}"
    ).encode("ascii")
    out += hdr + trailer + _pad4(110 + len(trailer))
    return bytes(out)


def append_overlay_to_initramfs(
    base_cpio_gz: Path,
    entries: list[CpioEntry],
    out_cpio_gz: Path,
) -> int:
    """Append compressed *entries* as a second gzip CPIO member onto *base_cpio_gz*."""
    overlay_cpio = build_newc_cpio(entries)
    overlay_gz = gzip.compress(overlay_cpio, compresslevel=9, mtime=0)
    out_cpio_gz.parent.mkdir(parents=True, exist_ok=True)
    base_data = base_cpio_gz.read_bytes()
    out_cpio_gz.write_bytes(base_data + overlay_gz)
    return len(base_data) + len(overlay_gz)


def entries_from_directory(src_dir: Path, target_prefix: str) -> list[CpioEntry]:
    """Collect regular files inside *src_dir* mapped under *target_prefix*."""
    entries: list[CpioEntry] = []
    prefix = target_prefix.strip("/")
    for root, _dirs, files in os.walk(src_dir):
        for fn in sorted(files):
            fp = Path(root) / fn
            rel = fp.relative_to(src_dir).as_posix()
            dst = f"{prefix}/{rel}" if prefix else rel
            entries.append(CpioEntry.file(dst, fp.read_bytes(), mode=0o644))
    return entries
