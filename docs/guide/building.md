# Building from Source

All `n72-linux` repositories expect a common workspace parent directory (`$W`), with out-of-tree outputs under `$W/build/` and private keys/extracted firmware under `$W/local/`.

```text
n72-linux-workspace/
├── linux/               # Kernel (branch: n72)
├── u-boot/              # Bootloader (branch: n72)
├── n72-uboot-loader/    # iOS untether hook & OS Picker
├── n72-alpine/          # Cross toolchain scripts, APK packaging, rootfs/initramfs
├── n72-gles/            # GLES 1.1 / EGL / GBM
├── n72-ui/              # Touch launcher (needs lvgl-src/lvgl v9.2.2)
├── n72-browser/         # NetSurf touch frontend
├── n72-retro/           # RetroArch & libretro cores
├── n72-string/          # ARM1176 memset/memcmp
├── touchHLE/            # Native ARMv6 touchHLE (branch: n72-native)
├── packages/            # Signed APK repo
├── build/               # Out-of-tree build artifacts (linux, u-boot, alpine, ...)
└── local/               # Private keys & extracted device firmware (never in git)
```

## 1. Kernel & U-Boot

Requires `arm-none-eabi-gcc`, `gmake`, `bison`, `flex`, `openssl@3`, and `gnu-sed`:

```sh
sh n72-alpine/toolchain/kernel.sh headers    # -> build/linux/usr/include
sh n72-alpine/toolchain/kernel.sh            # -> build/linux/arch/arm/boot/{zImage,dts/samsung/s5l8720-n72.dtb}
sh n72-alpine/toolchain/uboot.sh apple_n72_defconfig
sh n72-alpine/toolchain/uboot.sh             # -> build/u-boot/{u-boot.bin,tools/mkimage}
```

## 2. Userspace Cross-Compilation

Build the ARM1176 `musl` cross-GCC (`armv6-alpine-linux-musleabihf-gcc`) once via `n72-alpine/toolchain/build-toolchain.sh` (against `build/alpine/sysroot-armhf`), then:

```sh
bash n72-alpine/build.sh programs    # builds n72-gles, n72-ui, device tools, n72-player, libgstamc.so
sh n72-browser/build.sh              # builds NetSurf + n72 frontend -> build/n72-browser/
sh n72-retro/build.sh retroarch fceumm gambatte quicknes gpsp pcsx_rearmed apk-gpl
```

## 3. Packing `.apk` Packages, Rootfs, and `initramfs` (Docker)

```sh
docker build -t n72-alpine n72-alpine/docker
docker run --rm --privileged n72-alpine n72-binfmt   # once per Docker VM boot
docker run --rm -v "$PWD":/work -e N72_FIRMWARE_MODE=none \
    n72-alpine bash n72-alpine/build.sh packages root image initramfs
```

Set `N72_FIRMWARE_MODE=local` only for private local builds that embed `local/firmware/` and SSH keys. To pack a single package without rebuilding the rootfs:

```sh
docker run --rm -v "$PWD":/work n72-alpine bash n72-alpine/build.sh package n72-ui
```

## 4. FIT Image & `n72-uboot-loader`

```sh
bash n72-alpine/build.sh itb         # -> build/alpine/n72-alpine.itb (< 16 MiB DFU limit)

docker build -t ios-armv6-tc -f n72-alpine/docker/Dockerfile.ios-armv6 n72-alpine/docker
gmake -C n72-uboot-loader all        # -> kern_sploit.bin, picker.bin, prefs/N72Boot.bundle, n72-mkimg (also runs verify_bin.py)
python3 n72-uboot-loader/verify_bin.py n72-uboot-loader/kern_sploit.bin n72-uboot-loader/picker.bin
```
