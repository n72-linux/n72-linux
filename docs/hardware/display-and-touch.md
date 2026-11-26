# Hardware Reference: Display, Panel (`n72-lcd`), and Touch (`zephyr2`)

## Display Pipeline

- **Dual-Layer CLCD (`drivers/gpu/drm/tiny/n72-clcd.c`, `n72-clcd-video.c`):**
  - Takes over from `simple-framebuffer` at `0x0fc00000` (`320x480` portrait, `1280` B stride, `x8r8g8b8`)
  - Primary DRM plane renders desktop/UI (`XRGB8888`); hardware overlay plane (`n72-clcd-video`) scans out NV12/RGBA video frames directly without software CSC
- **MIPI DSI Panel (`drivers/gpu/drm/tiny/n72-lcd.c`, `apple,n72-lcd`):**
  - Controls panel sleep/unblank sequences; exposes `/sys/devices/platform/soc/38900000.lcd/panel_power` (`0` = blanked, `1` = active)
- **Backlight & ALS:** Driven via Dialog D1759 PMU (`apple-n72-pmu-core.c`) and I2C ambient light sensor (`isil,isl29003`)

## Multitouch (`drivers/input/touchscreen/zephyr2.c`)

- Connected on SPI (`apple,s5l8720-spi`, `apple,n72-multitouch`), with GPIO 6 (MCLK) explicitly untouched
- Requires runtime firmware & calibration blobs:
  - `apple/z2-n72.bin` (extracted from iOS `/usr/share/firmware/multitouch/iPod.mtprops`, key `Z2F53,1`)
  - `apple/z2-n72-cal.bin` (`multi-touch-calibration` property)
- Exposes statistics via `debugfs` at `/sys/kernel/debug/zephyr2/stats`
