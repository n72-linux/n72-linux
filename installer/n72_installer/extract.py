"""Firmware extractor for n72-linux (iPod touch 2G, N72AP, iOS 4.2.1).

Extracts all proprietary runtime blobs locally from either a pre-pulled
ios-dump directory or over SSH from a jailbroken device:
  - s5l8720-fmss/{read,program,erase,readid,reset,readbl}.seq
  - apple/amc-{mp3,aac,heaac,alac,audb,aacenc,test-bsu,test-de}.bin
  - apple-mbx/vgp.bin (parsed directly from dyld_shared_cache_armv6 / __TEXT.bin)
  - brcm/BCM.apple,n72.hcd (from /usr/sbin/BlueTool)
  - brcm/brcmfmac4325-sdio.{bin,txt}
  - apple/z2-n72.bin & apple/z2-n72-cal.bin
"""

from __future__ import annotations

import hashlib
import json
import plistlib
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

# Expected FMSS sequencer blocks inside decrypted iOS 4.2.1 kernelcache
FMSS_SEQS: dict[str, tuple[int, int, str]] = {
    "read.seq": (0x792B20, 4184, "bc2d7d8b5c017fc677c329ed01ffb910ac5b065ccd99b8e1686bf8e6b3a3047b"),
    "program.seq": (0x793B78, 3664, "817985de02ef2a9b89adabccc17472adc54a9f1af16c5ccf9aeab0873ae310c5"),
    "erase.seq": (0x794DD8, 752, "a33f2e0f515879fbf150236babe3987275f2d2ab0e3ecf08e516d5f2590bb5a8"),
    "readid.seq": (0x7950C8, 392, "a2c3d8b548ce04d59e244320b58c2772f36de8d7b4b1495842d357a4b4a108db"),
    "reset.seq": (0x795250, 216, "c655b4545f925aaa0512bc39f2445bc769a599a9d8172b8c4240a82f17b7cb42"),
    "readbl.seq": (0x795328, 1136, "2393a2005caf77f945b52cd605c0e3c2e02820004f5c79dc70e47d56da1eac40"),
}

# AppleAMC_r2 slice in iOS 4.2.1 kernelcache.dec
AMC_KEXT_KC_OFFSET = 0x643000
AMC_KEXT_LEN = 475136
AMC_KEXT_BASE = 0x8067A000
AMC_KEXT_SHA = "7d9dccfee05ac4db790e7a043e168faf81e53f304fce032cff2f3691078558a0"
AMC_REGION = (0x10000, 0x00000)
AMC_DEFAULT = {1: 0x10000, 2: 0x18000}

AMC_MMU = {
    0: [(2, 1, 0, 0, 0x0000, 0x119F, 0x10000), (10, 2, 1, 0, 0x0000, 0x172D, 0x18000),
        (11, 2, 0, 0, 0x1780, 0x187F, 0x1AF00), (12, 2, 1, 0, 0xFD80, 0xFDFF, 0x1FF00)],
    1: [(2, 1, 0, 0, 0x0000, 0x1BF8, 0x10000), (10, 2, 1, 0, 0x0000, 0x2E6F, 0x18000),
        (11, 2, 0, 0, 0x2E80, 0x2EFF, 0x1DD00), (12, 2, 1, 0, 0xFD80, 0xFDFF, 0x1FF00)],
    2: [(2, 1, 0, 0, 0x0000, 0x1FFF, 0x10000), (3, 1, 0, 0, 0x2000, 0x217F, 0x03A00),
        (4, 1, 0, 0, 0x2180, 0x22FF, 0x07A00), (5, 1, 0, 0, 0x2300, 0x247F, 0x0BA00),
        (6, 1, 0, 0, 0x2480, 0x25FF, 0x0FA00), (7, 1, 0, 1, 0x2600, 0x2DBE, 0x08000),
        (10, 2, 1, 0, 0x0000, 0x207F, 0x18000), (11, 2, 0, 0, 0x2080, 0x20E2, 0x1C100),
        (12, 2, 1, 0, 0x2180, 0x31CE, 0x1C300), (13, 2, 0, 0, 0x3200, 0x387F, 0x1E400),
        (14, 2, 0, 1, 0x3880, 0x5042, 0x0A000), (15, 2, 1, 0, 0xFD80, 0xFDFF, 0x1FF00)],
    3: [(2, 1, 0, 0, 0x0000, 0x1FFF, 0x10000), (3, 1, 0, 0, 0x2000, 0x20C7, 0x1E000),
        (10, 2, 1, 0, 0x0000, 0x2205, 0x18000), (11, 2, 0, 0, 0x2400, 0x2663, 0x1C500),
        (12, 2, 1, 0, 0xFD80, 0xFDFF, 0x1FF00)],
    4: [(2, 1, 0, 0, 0x0000, 0x0320, 0x10000), (10, 2, 1, 0, 0x0000, 0x15B8, 0x18000),
        (11, 2, 0, 0, 0x2000, 0x20F3, 0x1AC00), (12, 2, 1, 0, 0xFD80, 0xFDFF, 0x1FF00)],
    5: [(2, 1, 0, 0, 0x0000, 0x1F7F, 0x10000), (3, 1, 0, 0, 0x1F80, 0x264F, 0x0E400),
        (10, 2, 0, 0, 0x0000, 0x007F, 0x1A100), (11, 2, 1, 0, 0x0100, 0x117F, 0x18000),
        (12, 2, 0, 0, 0x1180, 0x1614, 0x1A300), (13, 2, 1, 0, 0x1680, 0x292C, 0x1B700),
        (14, 2, 0, 0, 0x2C80, 0x2E93, 0x1DD00), (15, 2, 1, 0, 0x2F00, 0x3A7F, 0x1E700),
        (16, 2, 0, 0, 0x3A80, 0x3AD6, 0x17E00), (17, 2, 1, 0, 0xFD80, 0xFDFF, 0x1FF00)],
}

AMC_ROOTS = [
    ("mp3", 0, 0x806A5F74), ("aac", 1, 0x806D3030), ("heaac", 2, 0x806EC698),
    ("alac", 3, 0x806B1CA8), ("audb", 4, 0x806AEBD0), ("aacenc", 5, 0x806C17F4),
    ("test-bsu", 0x10, 0x8069CF2C), ("test-de", 0x11, 0x8069D014),
]

AMC_VECTORS = {
    0: ("e5332ad1e10b985f37b25a1dac9423d817ac3139e51197d430d7514ac7bf0b3b", "9575767d8946b69f6f5c6f36b5804e419f561580622af9dd6f72f6c8c9613b51"),
    1: ("5abcee419a34fee8524e025d0076a9c8c813a350ac50912ebda16e79da561789", "c68e85eb148aae36714f962abed98f7cad02f5818c5e1c9c89be32f8dcc058af"),
    2: ("198a9bfe1f837da4fdfc0523e57a77d27c24cc89b1c1668e6325ea4ea37880cb", "24c6652b1fc4e9ca61ec94b191b5cb9e09dc5d794f930234a13eecd0ce10a8ad"),
    3: ("3797b903f669d2f988ce6aeacb21a9f10c6af103b9e5739b083e48f3548b7a84", "2c3aa43bc4a3525f8ff9281e5da2053edf40a46defa2fe925c4bef78bc9b9b78"),
    4: ("97f38f0c5a026f44933cf5060024e08cdd169258b77997ce7afcb89a91a29d1b", "139ee39b9f3c05c3fead410463d6dd544a8feafdcc9ee1344d0685537ad397ed"),
    5: ("a9c14a49d8e33d463ea80285be9c0a279412ef6499fa1764152c1278d625441a", "bdeeaabae7c1a85c085dd35e1b76a1a6a0015e14dc95143ada54dcd857c269ff"),
    0x10: ("8c274209c6da108b5bedfef86bef5e787f758c5cfeadcc989e0fae2f7477d3cd", "17e6129b49a980d03017f9c43cdc54e400536a4cfcd940c3a2093455c33acfae"),
    0x11: ("8c274209c6da108b5bedfef86bef5e787f758c5cfeadcc989e0fae2f7477d3cd", "2fdf512f227f2b35b9b357fc793c2e47e5e1ab59db9bce35fa3e5527e4b21497"),
}

# PowerVR MBX Lite VGP sections inside MBXGLEngine __TEXT (iOS 4.2.1):
# (section_cfg_0, section_cfg_1, prog_hdr, __TEXT_offset, byte_len)
MBX_VGP_SECTIONS = [
    (0x80000001, 0x02200100, 0x90000001, 0x3C528, 16),
    (0x80000002, 0x07200B02, 0x9002000B, 0x3C53C, 80),
    (0x80000004, 0x01001710, 0x90100017, 0x3C714, 64),
    (0x80000008, 0x00001C18, 0x9018001C, 0x3CACC, 40),
    (0x80000010, 0x02201E1D, 0x901D001E, 0x3CB18, 16),
    (0x80000020, 0x02202825, 0x90250028, 0x3CBC8, 32),
    (0x80000040, 0x00802C2C, 0x902C002C, 0x3CC88, 8),
    (0x80000080, 0x00803131, 0x90310031, 0x3CD1C, 8),
    (0x80000100, 0x02203636, 0x90360036, 0x3CDB0, 8),
    (0x80000200, 0x02004137, 0x90370041, 0x3CDBC, 88),
    (0x80000400, 0x00804D4B, 0x904B004D, 0x3CF8C, 24),
    (0x80000800, 0x0210544E, 0x904E0054, 0x3D004, 56),
    (0x80001000, 0x02106959, 0x90590069, 0x3D2EC, 136),
    (0x80002000, 0x01107B7B, 0x907B007B, 0x3D558, 8),
    (0x80004000, 0x0220807D, 0x907D0080, 0x3D588, 32),
    (0x80008000, 0x02208281, 0x90810082, 0x3D5C0, 16),
]

MBX_VGP_CONSTANTS = [
    0xA0770079, 0x3F800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3F800000, 0x00000000,
    0x00000000, 0x00000000, 0x00000000, 0x3F800000, 0x00000000, 0xA07A007C, 0x40E00000, 0x00000000,
    0x00000000, 0x00000000, 0x00000000, 0x40E00000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
    0x40E00000, 0x00000000, 0xA0100011, 0x00000000, 0x00000000, 0x3F800000, 0x3F800000, 0x00000000,
    0x00000000, 0xBF800000, 0x3F800000, 0xA0280029, 0x00000000, 0x00000000, 0x3F800000, 0x00000000,
    0x40E00000, 0x3F808084, 0x40E00000, 0x40E00000, 0xA0270027, 0x00800000, 0x00800000, 0x00800000,
    0x00800000,
]
MBX_VGP_SHA = "59a4d873440232c94129ab9732efae359fd3cb0e0f763f9d67b350ae379ed494"
Z2_FW_SHA = "2dfe3d85449b79ce9eabdcae4e251156044229d4545975366c7810593159fd21"
MBX_TEXT_SIZE = 0x40000


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decompress_lzss(src: bytes, expected_len: int | None = None) -> bytes:
    """Pure-Python Apple complzss decompressor for decrypted kernelcaches."""
    out = bytearray()
    ring = bytearray([0x20] * 4096)
    r = 4078
    i = 0
    n = len(src)
    flags = 0
    while i < n:
        flags >>= 1
        if (flags & 0x100) == 0:
            flags = src[i] | 0xFF00
            i += 1
            if i >= n:
                break
        if flags & 1:
            c = src[i]
            i += 1
            out.append(c)
            ring[r] = c
            r = (r + 1) & 4095
        else:
            if i + 1 >= n:
                break
            b0 = src[i]
            b1 = src[i + 1]
            i += 2
            pos = b0 | ((b1 & 0xF0) << 4)
            length = (b1 & 0x0F) + 3
            for k in range(length):
                c = ring[(pos + k) & 4095]
                out.append(c)
                ring[r] = c
                r = (r + 1) & 4095
        if expected_len and len(out) >= expected_len:
            return bytes(out[:expected_len])
    return bytes(out)


def decrypt_img3_kernelcache(img3_bytes: bytes, iv_hex: str, key_hex: str) -> bytes:
    """Decrypt an Apple Img3 kernelcache using *iv_hex* and *key_hex* via OpenSSL."""
    if img3_bytes[:4] != b"3gmI":
        raise ValueError("Not an Img3 container")
    off = 20
    data_payload = None
    while off + 12 <= len(img3_bytes):
        tag = img3_bytes[off:off + 4]
        total_len, data_len = struct.unpack_from("<II", img3_bytes, off + 4)
        if total_len < 12:
            break
        if tag == b"ATAD":
            data_payload = img3_bytes[off + 12 : off + 12 + data_len]
            break
        off += total_len
    if data_payload is None:
        raise ValueError("No DATA tag found inside Img3 container")
    with tempfile.NamedTemporaryFile() as tf:
        tf.write(data_payload)
        tf.flush()
        proc = subprocess.run(
            ["openssl", "enc", "-aes-256-cbc", "-d", "-nopad", "-K", key_hex, "-iv", iv_hex, "-in", tf.name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"openssl kernelcache decryption failed: {proc.stderr.decode(errors='replace')}")
        dec = proc.stdout
    if dec[:8] == b"complzss":
        uncomp_len, comp_len = struct.unpack_from(">II", dec, 12)
        return decompress_lzss(dec[0x180 : 0x180 + comp_len], expected_len=uncomp_len)
    return dec


def extract_fmss_seqs(kc: bytes) -> dict[str, bytes]:
    """Carve and verify all 6 S5L8720 FMSS microcode sequence files from *kc*."""
    out: dict[str, bytes] = {}
    for name, (off, length, expected_sha) in FMSS_SEQS.items():
        blob = kc[off : off + length]
        if sha256_hex(blob) != expected_sha:
            # Fallback scan in case offset differs across kernel builds
            raise ValueError(f"FMSS {name} SHA-256 mismatch at offset {off:#x}")
        out[name] = blob
    return out


def _amc_mmu_regs(t: int) -> list[int]:
    regs = [0] * 18
    for ent, _mem, c16, rg, st, en, a0 in AMC_MMU.get(t, []):
        cb = 2 if c16 else 4
        base8 = ((a0 - (st & ~0x7F) * cb) >> 8) & 0x7FF
        regs[ent] = (1 << 31 | c16 << 30 | rg << 29 | base8 << 18 | ((en >> 7) & 0x1FF) << 9 | ((st >> 7) & 0x1FF))
    return regs


def _amc_segments(k: bytes, root: int):
    def w(va: int) -> int:
        return struct.unpack_from("<I", k, va - AMC_KEXT_BASE)[0]

    for i in range(w(root)):
        s = w(root + 4) + 16 * i
        mem, sec, ch = w(s), w(s + 4), w(s + 12)
        chunks = []
        while ch:
            chunks.append((w(ch), w(ch + 8), w(ch + 12)))
            ch = w(ch + 4)
        yield mem, sec, chunks


def _amc_writes(k: bytes, t: int, root: int, section: int):
    ents = AMC_MMU.get(t, [])
    for mem, sec, chunks in _amc_segments(k, root):
        if sec != section:
            continue
        for n_, (addr, n, data) in enumerate(chunks):
            src = k[data - AMC_KEXT_BASE : data - AMC_KEXT_BASE + 4 * n]
            if mem == 0:
                yield AMC_REGION[0] + (n_ << 14) + 4 * addr, src
                continue
            me = [e for e in ents if e[1] == mem]
            if not me:
                yield AMC_REGION[0] + AMC_DEFAULT[mem] + 4 * addr, src
                continue
            for _, _, c16, rg, st, en, a0 in me:
                lo = max(addr, st)
                hi = min(addr + n - 1, (((en >> 7) + 1) << 7) - 1)
                if lo > hi:
                    continue
                if c16:
                    b = b"".join(src[4 * (a - addr) : 4 * (a - addr) + 2] for a in range(lo, hi + 1))
                    yield AMC_REGION[rg] + a0 + 2 * (lo - st), b
                else:
                    yield AMC_REGION[rg] + a0 + 4 * (lo - st), src[4 * (lo - addr) : 4 * (hi - addr + 1)]


def _amc_coalesce(ws):
    out: list[list] = []
    for off, b in ws:
        if out and out[-1][0] + len(out[-1][1]) == off:
            out[-1][1].extend(b)
        else:
            out.append([off, bytearray(b)])
    return out


def extract_amc_codecs(kext_bytes: bytes) -> dict[str, bytes]:
    """Extract and SHA-256-verify all 8 AMC audio codec images from AppleAMC_r2 kext."""
    if sha256_hex(kext_bytes) != AMC_KEXT_SHA:
        raise ValueError("Unexpected AppleAMC_r2 kext SHA-256 (expected iOS 4.2.1 162.0.0)")
    out: dict[str, bytes] = {}
    for name, t, root in AMC_ROOTS:
        img = bytearray(0x30000)
        f = bytearray(b"AMCF" + struct.pack("<3I", 1, t, 18) + struct.pack("<18I", *_amc_mmu_regs(t)))
        for sec in (0, 1):
            recs = _amc_coalesce(_amc_writes(kext_bytes, t, root, sec))
            f += struct.pack("<I", len(recs))
            for off, b in recs:
                img[off : off + len(b)] = b
                f += struct.pack("<2I", off, len(b)) + b + b"\x00" * (-len(b) % 4)
            if sha256_hex(img) != AMC_VECTORS[t][sec]:
                raise ValueError(f"AMC codec {name} section {sec} SRAM hash mismatch")
        out[f"amc-{name}.bin"] = bytes(f)
    return out


def parse_dsc_images(dsc_header: bytes) -> list[tuple[int, int]]:
    """Return (file_offset, path_offset) pairs from a dyld_v1 armv6 header."""
    if not dsc_header.startswith(b"dyld_v1   armv6"):
        raise ValueError("Not a dyld_v1 armv6 shared cache")
    map_off, map_cnt, img_off, img_cnt = struct.unpack_from("<IIII", dsc_header, 16)
    mappings = [
        struct.unpack_from("<QQQII", dsc_header, map_off + 32 * i)[:3]
        for i in range(map_cnt)
    ]
    out: list[tuple[int, int]] = []
    for i in range(img_cnt):
        addr, _mod, _inode, path_off, _pad = struct.unpack_from("<QQQII", dsc_header, img_off + 32 * i)
        for va, sz, foff in mappings:
            if va <= addr < va + sz:
                out.append((foff + (addr - va), path_off))
                break
    return out


def find_mbx_glengine_offset_in_dsc_file(dsc_file) -> int:
    """Locate MBXGLEngine __TEXT file offset from a seekable dyld_shared_cache stream."""
    dsc_file.seek(0)
    hdr = dsc_file.read(65536)
    target = b"/System/Library/Frameworks/OpenGLES.framework/MBXGLEngine.bundle/MBXGLEngine"
    for foff, path_off in parse_dsc_images(hdr):
        if path_off < len(hdr):
            end = hdr.find(b"\x00", path_off)
            raw = hdr[path_off : end if end != -1 else path_off + 256]
        else:
            dsc_file.seek(path_off)
            raw = dsc_file.read(256).split(b"\x00", 1)[0]
        if raw == target:
            return foff
    raise ValueError("MBXGLEngine not found in dyld_shared_cache")


def extract_vgp_from_mbx_text(mbx_text: bytes) -> bytes:
    """Assemble and verify apple-mbx/vgp.bin from MBXGLEngine __TEXT bytes."""
    buf = bytearray()
    for cfg0, cfg1, phdr, off, nbytes in MBX_VGP_SECTIONS:
        buf += struct.pack("<3I", cfg0, cfg1, phdr)
        buf += mbx_text[off : off + nbytes]
    buf += struct.pack(f"<{len(MBX_VGP_CONSTANTS)}I", *MBX_VGP_CONSTANTS)
    out = bytes(buf)
    if sha256_hex(out) != MBX_VGP_SHA:
        raise ValueError("Constructed vgp.bin SHA-256 mismatch")
    return out


def extract_bt_patch(bluetool_bytes: bytes, module: bytes = b"Olympic N72") -> bytes:
    """Extract the BCM4325D0 HCD patch matching *module* from /usr/sbin/BlueTool."""
    found: list[bytes] = []
    o = 0
    while True:
        h = bluetool_bytes.find(b"\x4C\xFC", o)
        if h < 0:
            break
        p, n = h, 0
        while p + 3 <= len(bluetool_bytes) and bluetool_bytes[p : p + 2] == b"\x4C\xFC":
            p += 3 + bluetool_bytes[p + 2]
            n += 1
        if n > 3 and bluetool_bytes[p : p + 7] == bytes.fromhex("4efc04ffffffff"):
            cand = bluetool_bytes[h : p + 7]
            if module in cand:
                found.append(cand)
            o = p + 7
        else:
            o = h + 2
    if len(found) != 1:
        raise ValueError(f"Expected 1 BlueTool patch matching {module!r}, got {len(found)}")
    return found[0]


def extract_z2_from_mtprops(mtprops_bytes: bytes, key: str = "Z2F53,1") -> bytes:
    """Extract Zephyr2 multitouch firmware from iPod.mtprops binary plist."""
    pl = plistlib.loads(mtprops_bytes)
    if key not in pl or "Constructed Firmware" not in pl[key]:
        raise ValueError(f"Missing {key}.Constructed Firmware in iPod.mtprops")
    fw = bytes(pl[key]["Constructed Firmware"])
    if sha256_hex(fw) != Z2_FW_SHA:
        raise ValueError("Z2 firmware SHA-256 mismatch")
    return fw


def _write_blob(root: Path, rel: str, data: bytes, manifest: dict[str, str]) -> None:
    dst = root / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    manifest[rel] = sha256_hex(data)


def extract_from_offline_dump(
    dump_dir: Path,
    out_dir: Path,
    kernelcache_override: Path | None = None,
) -> dict[str, str]:
    """Extract and verify all N72 firmware blobs from an offline ios-dump tree."""
    manifest: dict[str, str] = {}
    out_dir.mkdir(parents=True, exist_ok=True)

    kc_path = kernelcache_override or (dump_dir / "kernelcache.dec")
    if not kc_path.is_file():
        raise FileNotFoundError(f"Decrypted kernelcache required at {kc_path}")
    kc = kc_path.read_bytes()

    for name, data in extract_fmss_seqs(kc).items():
        _write_blob(out_dir, f"s5l8720-fmss/{name}", data, manifest)

    kext_path = dump_dir / "AppleAMC_r2" / "kext.bin"
    kext_bytes = kext_path.read_bytes() if kext_path.is_file() else kc[AMC_KEXT_KC_OFFSET : AMC_KEXT_KC_OFFSET + AMC_KEXT_LEN]
    for name, data in extract_amc_codecs(kext_bytes).items():
        _write_blob(out_dir, f"apple/{name}", data, manifest)

    dsc_path = dump_dir / "dyld_shared_cache_armv6"
    gl_text_path = dump_dir / "glengine" / "__TEXT.bin"
    if dsc_path.is_file():
        with dsc_path.open("rb") as f:
            off = find_mbx_glengine_offset_in_dsc_file(f)
            f.seek(off)
            mbx_text = f.read(MBX_TEXT_SIZE)
    elif gl_text_path.is_file():
        mbx_text = gl_text_path.read_bytes()
    else:
        raise FileNotFoundError("Need dyld_shared_cache_armv6 or glengine/__TEXT.bin for vgp.bin")
    _write_blob(out_dir, "apple-mbx/vgp.bin", extract_vgp_from_mbx_text(mbx_text), manifest)

    bt_path = dump_dir / "system" / "usr-sbin" / "BlueTool"
    if not bt_path.is_file():
        bt_path = dump_dir / "usr" / "sbin" / "BlueTool"
    _write_blob(out_dir, "brcm/BCM.apple,n72.hcd", extract_bt_patch(bt_path.read_bytes()), manifest)

    wifi_bin = dump_dir / "firmware" / "wifi" / "4325b0" / "default.bin"
    wifi_txt = dump_dir / "firmware" / "wifi" / "4325b0" / "bcm94325sdgmdl2.txt"
    _write_blob(out_dir, "brcm/brcmfmac4325-sdio.bin", wifi_bin.read_bytes(), manifest)
    _write_blob(out_dir, "brcm/brcmfmac4325-sdio.txt", wifi_txt.read_bytes(), manifest)

    mtprops = dump_dir / "firmware" / "multitouch" / "iPod.mtprops"
    z2_raw = dump_dir / "firmware" / "multitouch" / "Z2F53-0x0051.bin"
    z2_data = extract_z2_from_mtprops(mtprops.read_bytes()) if mtprops.is_file() else z2_raw.read_bytes()
    _write_blob(out_dir, "apple/z2-n72.bin", z2_data, manifest)

    cal_path = dump_dir / "multi-touch-calibration.bin"
    _write_blob(out_dir, "apple/z2-n72-cal.bin", cal_path.read_bytes(), manifest)

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def extract_from_live_device(
    read_remote_fn: Callable[[str], bytes],
    run_remote_fn: Callable[[str], bytes],
    out_dir: Path,
    kernelcache_path: Path | None = None,
    kc_iv: str | None = None,
    kc_key: str | None = None,
) -> dict[str, str]:
    """Extract and verify all N72 firmware blobs over SSH from a jailbroken iPod touch 2G."""
    manifest: dict[str, str] = {}
    out_dir.mkdir(parents=True, exist_ok=True)

    if kernelcache_path and kernelcache_path.is_file():
        kc = kernelcache_path.read_bytes()
        if kc[:4] == b"3gmI":
            if not (kc_iv and kc_key):
                raise ValueError("Encrypted Img3 kernelcache provided without --kc-iv and --kc-key")
            kc = decrypt_img3_kernelcache(kc, kc_iv, kc_key)
    else:
        raw_kc = read_remote_fn("/System/Library/Caches/com.apple.kernelcaches/kernelcache")
        if raw_kc[:4] == b"3gmI":
            if not (kc_iv and kc_key):
                raise ValueError(
                    "On-device kernelcache is encrypted Img3; pass --kernelcache <decrypted.dec> "
                    "or --kc-iv and --kc-key"
                )
            kc = decrypt_img3_kernelcache(raw_kc, kc_iv, kc_key)
        else:
            kc = raw_kc

    for name, data in extract_fmss_seqs(kc).items():
        _write_blob(out_dir, f"s5l8720-fmss/{name}", data, manifest)

    kext_bytes = kc[AMC_KEXT_KC_OFFSET : AMC_KEXT_KC_OFFSET + AMC_KEXT_LEN]
    for name, data in extract_amc_codecs(kext_bytes).items():
        _write_blob(out_dir, f"apple/{name}", data, manifest)

    dsc_hdr = run_remote_fn(
        "dd if=/System/Library/Caches/com.apple.dyld/dyld_shared_cache_armv6 bs=16384 count=1 2>/dev/null"
    )
    dsc_imgs = parse_dsc_images(dsc_hdr)
    # Fast probe known iOS 4.2.1 slot / offset first, otherwise scan path_offs via dd
    candidates = sorted(dsc_imgs, key=lambda pair: 0 if pair[0] == 0x2EA6000 else 1)
    dsc_off = None
    for foff, _path_off in candidates:
        page = run_remote_fn(
            f"dd if=/System/Library/Caches/com.apple.dyld/dyld_shared_cache_armv6 bs=4096 skip={foff // 4096} count=1 2>/dev/null"
        )
        if b"MBXGLEngine.bundle/MBXGLEngine" in page:
            dsc_off = foff
            break
    if dsc_off is None:
        raise ValueError("MBXGLEngine not found in remote dyld_shared_cache_armv6")
    mbx_text = run_remote_fn(
        f"dd if=/System/Library/Caches/com.apple.dyld/dyld_shared_cache_armv6 bs=4096 "
        f"skip={dsc_off // 4096} count={MBX_TEXT_SIZE // 4096} 2>/dev/null"
    )
    _write_blob(out_dir, "apple-mbx/vgp.bin", extract_vgp_from_mbx_text(mbx_text), manifest)

    bluetool = read_remote_fn("/usr/sbin/BlueTool")
    _write_blob(out_dir, "brcm/BCM.apple,n72.hcd", extract_bt_patch(bluetool), manifest)

    _write_blob(
        out_dir,
        "brcm/brcmfmac4325-sdio.bin",
        read_remote_fn("/usr/share/firmware/wifi/4325b0/default.bin"),
        manifest,
    )
    _write_blob(
        out_dir,
        "brcm/brcmfmac4325-sdio.txt",
        read_remote_fn("/usr/share/firmware/wifi/4325b0/bcm94325sdgmdl2.txt"),
        manifest,
    )

    mtprops = read_remote_fn("/usr/share/firmware/multitouch/iPod.mtprops")
    _write_blob(out_dir, "apple/z2-n72.bin", extract_z2_from_mtprops(mtprops), manifest)

    # Read 256-byte multi-touch-calibration directly from ioreg via python/perl/ioreg
    cal_raw = run_remote_fn(
        r"ioreg -rn AppleMultitouchSPI -a | grep -A4 multi-touch-calibration | tail -n 1"
    )
    if len(cal_raw) == 256:
        cal_data = cal_raw
    else:
        # Base64 XML plist parse
        plist_xml = run_remote_fn("ioreg -rn AppleMultitouchSPI -a")
        parsed = plistlib.loads(plist_xml)
        cal_data = b""
        stack = list(parsed) if isinstance(parsed, list) else [parsed]
        while stack and not cal_data:
            node = stack.pop(0)
            if isinstance(node, dict):
                if "multi-touch-calibration" in node and isinstance(node["multi-touch-calibration"], bytes):
                    cal_data = node["multi-touch-calibration"]
                    break
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
        if not cal_data:
            raise ValueError("Could not extract multi-touch-calibration from ioreg")
    _write_blob(out_dir, "apple/z2-n72-cal.bin", cal_data, manifest)

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
