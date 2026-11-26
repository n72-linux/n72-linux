# Architecture: NAND Storage (`s5l8720-fmss`, `n72-vsvfl`, `n72-yaftl`)

## Design Goals

The iPod touch 2G shares one MLC raw NAND array between iOS 4.2.1 (system + user data partitions managed by Apple VSVFL/YAFTL) and Linux. Rather than repartitioning raw NAND or risking iOS metadata corruption, Linux boots inside a preallocated contiguous-extent file (`/private/var/linux.img`, on `/dev/nanddata`) on the iOS data volume.

## Kernel Driver Layers (`drivers/block/n72-nand/`)

1. **`s5l8720-fmss.c`:**
   - Drives the S5L8720 Flash Memory Subsystem (`0x38a00000`) using sequencer microprograms loaded via `request_firmware`:
     - `s5l8720-fmss/reset.seq`
     - `s5l8720-fmss/readid.seq`
     - `s5l8720-fmss/read.seq`
     - `s5l8720-fmss/program.seq`
     - `s5l8720-fmss/erase.seq`
2. **`n72-vsvfl.c`:**
   - Clean-room Virtual-to-Physical Strike/VFL layer handling bad blocks, block mapping, and spare-area ECC/metadata compatibility with the on-flash iOS layout.
3. **`n72-yaftl-core.c` & `n72-yaftl-blk.c`:**
   - Clean-room YAFTL wear-leveling translation layer + block device interface exposing `/dev/nandlinux`.
   - Controlled safely via `/sys/devices/platform/soc/38a00000.flash-controller/image`:
     - `new <partition>` begins a sector-extent list for `linux.img`
     - `ext <start_sector> <sector_count>` registers file extents (whole `4 KiB` FTL pages)
     - `commit` exposes `/dev/nandlinux` read-only
     - `rw` enables writes (respecting module safety controls)

## Initramfs Attachment Flow

At boot, `n72-alpine/initramfs/sbin/n72-rootimg` mounts `/dev/nanddata` read-only and calls `n72-img attach -w /mnt/data/linux.img` to parse the HFS+ extents, feed the extent map into `/sys/devices/platform/soc/38a00000.flash-controller/image`, mount `/dev/nandlinux` as `/newroot` (`ext4` `noatime,commit=15`), and hand off to OpenRC.
