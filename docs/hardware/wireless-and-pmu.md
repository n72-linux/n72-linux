# Hardware Reference: Wireless (`BCM4325`), Sensors, and Power (`D1759` PMU)

## BCM4325 Wi-Fi & Bluetooth Combo

- **Shared Power:** Controlled via `wlbt_power` (`regulator-fixed`, `3.3 V`, always-on) and Wi-Fi reset GPIO 117 (`wifi_pwrseq`, `50 ms` post-power delay)
- **Wi-Fi (`brcm,bcm4329-fmac` over `apple,s5l8900-sdio`):**
  - Requires `brcm/brcmfmac4325-sdio.bin` (`default.bin`) and `brcm/brcmfmac4325-sdio.txt` (`bcm94325sdgmdl2.txt`)
  - Managed via `n72-wifi` (`wpa_supplicant` `-D nl80211,wext` + `udhcpc`)
- **Bluetooth (`brcm,bcm4329-bt` on `apple,s5l8720-uart` UART1):**
  - Requires Apple HCD patch `brcm/BCM.apple,n72.hcd` extracted from `/usr/sbin/BlueTool` (needed for reliable A2DP streaming without stalls)
  - Userspace audio routing via `bluez` + `bluez-alsa` (custom `aports/bluez-alsa` OpenRC fix in `n72-alpine`)

## Power Management Unit (`apple,n72-pmu`)

- **Dialog D1759 (`drivers/mfd/apple-n72-pmu-core.c`)** on I2C0:
  - Supplies core (`DOWN0`), analog/touch (`LDO3` / `LDO4`), RTC, backlight LED boost, USB charger detection, and `simple-battery` OCV curve (`3.0 V - 4.2 V`)
  - Handles headphone jack interrupt and Mikey headset accessory interrupt on `PMU GPIO 2` (`INT2` bit 6; shared with `cd3272-mikey`; `PMU GPIO 7` is not implemented in Linux)

## Sensors & Buttons

- **Accelerometer (`st,lis3lv02d`):** LIS331DL on I2C0 with orientation & motion wake
- **Headset Jack (`apple,cd3272-mikey`):** Button/accessory detection on I2C1
- **Hardware Buttons (`gpio-keys`):** `Home`, `Power`, `Volume Up`, `Volume Down`
