"""Download and verify n72-linux GitHub Release assets."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tarfile
import urllib.parse
import urllib.request

DEFAULT_REPO = "n72-linux/n72-linux"
EXEC_ASSETS = {"n72-mkimg", "picker.bin", "kern_sploit.bin"}


def resolve_release_tag(tag: str, repo: str = DEFAULT_REPO) -> str:
    """Resolve 'latest' via the GitHub Releases API or return explicit *tag*."""
    if tag != "latest":
        return tag
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "n72-install"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    resolved = data.get("tag_name")
    if not resolved or not isinstance(resolved, str):
        raise ValueError(f"Could not determine latest release tag from {url}")
    return resolved


def parse_sha256sums(text: str) -> dict[str, str]:
    """Parse `<64-hex>  <filename>` lines, rejecting path traversal."""
    checksums: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise ValueError(f"Malformed SHA256SUMS line: {raw!r}")
        digest, name = parts[0].lower(), parts[1].strip()
        if name.startswith("./"):
            name = name[2:]
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"Invalid SHA-256 digest in SHA256SUMS: {digest!r}")
        if not name or "/" in name or "\\" in name or name in (".", ".."):
            raise ValueError(f"Unsafe asset filename in SHA256SUMS: {name!r}")
        checksums[name] = digest
    if not checksums:
        raise ValueError("SHA256SUMS.txt contained no entries")
    return checksums


def safe_extract_tar_gz(archive: Path, dest: Path) -> None:
    """Safely extract *archive* into *dest*, preventing path traversal and escaping symlinks."""
    root = dest.resolve()
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        for m in members:
            p = Path(m.name)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError(f"Unsafe archive member path: {m.name}")
            target = (root / p).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"Archive member escapes destination: {m.name}")
            if m.issym() or m.islnk():
                link_base = root if m.islnk() else target.parent
                link_target = (link_base / m.linkname).resolve()
                if link_target != root and root not in link_target.parents:
                    raise ValueError(f"Archive link escapes destination: {m.name} -> {m.linkname}")
            if m.ischr() or m.isblk() or m.isfifo():
                raise ValueError(f"Unsupported special file in archive: {m.name}")
        tf.extractall(root, members=members)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _download_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "n72-install"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def _download_to_file(url: str, dst: Path, expected_sha: str) -> None:
    part = dst.with_name(dst.name + ".part")
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "n72-install"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp, part.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                h.update(chunk)
                out.write(chunk)
        got = h.hexdigest()
        if got != expected_sha:
            raise ValueError(f"Checksum mismatch for {dst.name}: expected {expected_sha}, got {got}")
        os.replace(part, dst)
    except Exception:
        if part.exists():
            part.unlink()
        raise


def download_release(
    tag: str,
    out_dir: Path,
    repo: str = DEFAULT_REPO,
    base_url: str | None = None,
    unpack_prefs: bool = True,
) -> dict[str, str]:
    """Download all release assets listed in SHA256SUMS.txt, verify hashes, and unpack prefs bundle."""
    resolved = tag if base_url else resolve_release_tag(tag, repo=repo)
    base = (base_url.rstrip("/") if base_url else f"https://github.com/{repo}/releases/download/{urllib.parse.quote(resolved)}")

    out_dir.mkdir(parents=True, exist_ok=True)
    sums_text = _download_bytes(f"{base}/SHA256SUMS.txt").decode("utf-8")
    (out_dir / "SHA256SUMS.txt").write_text(sums_text, encoding="utf-8")
    checksums = parse_sha256sums(sums_text)

    for filename, expected_sha in checksums.items():
        dst = out_dir / filename
        if dst.is_file() and _sha256_file(dst) == expected_sha:
            pass
        else:
            _download_to_file(f"{base}/{urllib.parse.quote(filename)}", dst, expected_sha)
        if filename in EXEC_ASSETS and dst.is_file():
            os.chmod(dst, 0o755)

    bundle_tgz = out_dir / "N72Boot.bundle.tar.gz"
    if unpack_prefs and bundle_tgz.is_file():
        safe_extract_tar_gz(bundle_tgz, out_dir)

    return checksums
