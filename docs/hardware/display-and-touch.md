# Hardware Reference: Display, Panel (`n72-lcd`), and Touch (`zephyr2`)

## Display Pipeline

- **3-Layer CLCD (`drivers/gpu/drm/tiny/n72-clcd.c`, `n72-clcd-mie.c`, `n72-clcd-video.c`):**
  - Takes over from `simple-framebuffer` at `0x0fc00000` (`320x480` portrait, `1280` B stride, `x8r8g8b8`)
  - Exposes three DRM planes: primary `XRGB8888` (`n72-clcd.c`), shell overlay (`ARGB8888`, `ARGB1555`, `ARGB4444` in `n72-clcd.c`), and video overlay (`NV12` / 16-bit RGB w/ BT.709 & full-range CSC in `n72-clcd-video.c`), plus `bg_color`, 256-entry `GAMMA_LUT` (Night Shift), and opt-in MIE content-adaptive backlight (`n72-clcd-mie.c`)
- **MIPI DSI Panel (`drivers/gpu/drm/tiny/n72-lcd.c`, `apple,n72-lcd`):**
  - Controls panel sleep/unblank sequences and Pinot ESD IRQ recovery/register save-restore; exposes `/sys/devices/platform/soc/38900000.lcd/panel_power` (`0` = blanked, `1` = active)
- **Backlight & ALS:** Backlight sub-device `drivers/video/backlight/apple-n72-pmu-backlight.c` (child of `apple-n72-pmu-core.c`) and I2C ambient light sensor (`isil,isl29003` at 400 kHz I2C with calibrated N72 3-curve lux + IRQ)

## Multitouch (`drivers/input/touchscreen/zephyr2.c`)

- Connected on SPI4 (`spi@3e100000`, `apple,s5l8720-spi` with interrupt PIO and DMAC1 LLI TX DMA, `apple,n72-multitouch`; CS GPIO 87, reset GPIO 86, IRQ `0x6d`)
- Requires runtime firmware & calibration blobs:
  - `apple/z2-n72.bin` (extracted from iOS `/usr/share/firmware/multitouch/iPod.mtprops`, key `Z2F53,1`)
  - `apple/z2-n72-cal.bin` (`multi-touch-calibration` property)
- Exposes statistics via `debugfs` at `/sys/kernel/debug/zephyr2/stats`
