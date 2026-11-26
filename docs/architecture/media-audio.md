# Architecture: Audio & Video Stack

## 1. Audio Path (`CS42L58`, `LM48821`, and `S5L8720 AMC`)

- **Codec & Clocking:** S5L8720 I2S0 connects to a Cirrus Logic `CS42L58` codec (`simple-audio-card`), clocked from the free-running `6 MHz` `MCLK` on pad GPIO 6 (function 2).
- **Amplifier & Jack Detection:** Headphones connect directly to `CS42L58` HP outputs; the internal speaker is driven through a `TI LM48821` amplifier (`Speaker Amp Switch` ALSA control switched by `n72-ui` on `SW_HEADPHONE_INSERT` / `cd3272-mikey`), while `n72-audio-route` switches ALSA's default output between Bluetooth A2DP (`bluealsa`) and local audio.
- **Audio Coprocessor (`drivers/misc/s5l8720-amc.c`, `apple,s5l8720-amc`):**
  - Offloads compressed audio decode/encode onto the SoC DSP using SRAM codec images loaded on demand:
    - `apple/amc-mp3.bin` (`0x1200`)
    - `apple/amc-aac.bin` (`0x1000`)
    - `apple/amc-heaac.bin` (`0x2000`)
    - `apple/amc-alac.bin` (`0x4000`)
    - `apple/amc-audb.bin` (`0x0140`)
    - `apple/amc-aacenc.bin` (`0x1000`)
  - Exposed to GStreamer via `libgstamc.so` (`amcdec`) and used directly by `touchHLE` and `n72-player`.

## 2. Hardware Video Decode & Scaling (`drivers/media/platform/apple/`)

- **H.264 Decoder (`s5l8720-h264*.c`, `apple,s5l8720-h264`):** V4L2 stateless decoder (`v4l2slh264dec`); **MPEG-4 Decoder (`s5l8720-mpvd*.c`, `apple,s5l8720-mpvd`):** V4L2 stateful decoder (MPEG-4 Part 2 and H.263). Both output tiled/NV12 frames in contiguous DMA buffers.
- **Hardware Scaler (`s5l8720-scaler.c`, `apple,s5l8720-scaler`):** V4L2 mem2mem scaler/CSC (`gen-s5l8720-scaler-coef.py` filter coefficients) used for video playback and RetroArch/video frame presentation.
- **`n72-player`:** GStreamer + DRM/KMS video player combining `amcdec` (when AMC audio applies) + hardware video decode -> `n72-clcd` overlay plane (`display-to-process` KMS master handoff used by `n72-ui` and `touchHLE`).
