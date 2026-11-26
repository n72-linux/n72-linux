# Bring-up Milestones & History

Key milestones in the `n72-linux` port for the iPod touch (2nd generation) (`N72AP`, `S5L8720`):

- **SoC & Boot Bring-up:** Extended `freemyipod` S5L87xx work to S5L8720 (`gpio-s5l8720`, `clk-s5l8720-gate`, `timer-s5l8720`, `i2c-s5l8702`, `s5l8720-spi`, PL080 DMA, D1759 PMU).
- **Untethered Dual-Boot & OS Picker:** Built `n72-uboot-loader` (`kern_sploit`, framebuffer `n72-picker`, iOS Settings `N72Boot.bundle`) and untethered `u-boot` (`apple_n72_defconfig`) with runtime gamma/quiesce and automatic DFU fallback.
- **Persistent NAND Rootfs (`linux.img`):** Implemented `s5l8720-fmss`, `n72-vsvfl`, `n72-yaftl`, and `n72-img` so Alpine Linux runs safely off `/dev/nandlinux` inside an iOS data-volume file without repartitioning NAND.
- **Power Management & Suspend:** Implemented S5L8720 deep sleep (`pm-n72.c` computing AES-128-UID LLB sleep tokens), `cpuidle-s5l8720`, and `DOWN0` voltage scaling.
- **Display & PowerVR MBX Lite 3D:** Built `n72-lcd`, dual-layer `n72-clcd` KMS, `apple-mbx` DRM render node, and [`n72-gles`](https://github.com/n72-linux/n72-gles) (GLES 1.1 / EGL / GBM).
- **Media, Wi-Fi, & Bluetooth:** Enabled CS42L58 audio, `s5l8720-amc` hardware audio codecs, H.264/MPEG-4 hardware video decode + V4L2 scaler, BCM4325B0 Wi-Fi, and Bluetooth A2DP (`bluez-alsa`).
- **Desktop & Apps:** Switched userspace to Alpine `v3.24` (`armhf`, musl) with `n72-ui`, `n72-browser` (NetSurf), `n72-retro` (RetroArch), `n72-string` (ARM1176 assembly), and `touchHLE` native ARMv6 execution.
- **Release Engineering:** Split monolithic images into signed per-component `.apk` packages, decoupled proprietary blobs into `n72-install` host-side extraction, and cleaned repository commit histories.
