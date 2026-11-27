# Architecture: Graphics Stack (`n72-clcd`, `apple-mbx`, `n72-gles`)

## 1. Display Controller (`drivers/gpu/drm/tiny/n72-clcd.c`)

- Inherits the `320x480` `XRGB8888` scanout framebuffer at `0x0fc00000` configured by U-Boot (`simple-framebuffer`).
- Provides a Linux DRM/KMS mode-setting device (`apple,n72-display`) with primary `XRGB8888` layer, shell overlay layer (`ARGB8888`, `ARGB1555`, `ARGB4444` in `n72-clcd.c`), and a dedicated hardware video `NV12`/16-bit RGB overlay plane (`n72-clcd-video.c`) with BT.709/full-range CSC, configurable `bg_color`, 256-entry `GAMMA_LUT` (Night Shift), and opt-in MIE content-adaptive backlight (`n72-clcd-mie.c`).
- Panel power sequencing and Pinot ESD IRQ recovery/register save-restore live in `n72-lcd.c` (`apple,n72-lcd`).

## 2. PowerVR MBX Lite Kernel Driver (`drivers/gpu/drm/mbx/`)

- Manages the `0x3b000000` MBX Lite core + `0x39400000` wrapper (`apple,s5l8720-mbx`, PL080 DMA feed channel `dmac1:5`).
- Exposes a DRM render node (`/dev/dri/renderD*`, driver `"apple-mbx"`) for contiguous GEM buffer objects (`PRIME` exportable for KMS page-flipping/overlays) and TA (Tile Accelerator) command submission (`<drm/apple_mbx_drm.h>`).
- Loads VGP (Vertex Geometry Processor) microcode via `firmware_request_nowarn("apple-mbx/vgp.bin")` in `apple-mbx-ta.c`.
- Exposes hardware counters and registers at `/sys/kernel/debug/apple-mbx/{regs,stats}`.

## 3. Userspace OpenGL ES 1.1 & EGL (`n72-gles`)

[`n72-gles`](https://github.com/n72-linux/n72-gles) implements OpenGL ES 1.1 Common, EGL 1.4, and `libgbm` (`libEGL.so.1`, `libGLESv1_CM.so.1`, `libgbm.so.1`, `libn72gles.so.1`):
- Uses VGPLite hardware transform & lighting (`gl_vgp.c` + `be_mbx_tnl.c`) by default (perspective-correct texturing, hardware fog via `OD1.w`, `GL_CLIP_PLANE0`, native hardware lines/points, up to 8 directional lights, clipping/culling), falling back to a CPU VFPv2 front end (`armv6-alpine-linux-musleabihf-`, `-O2 -fno-stack-protector`) for unsupported draws, with 2 texture units (`GL_TEXTURE1`), full `GL_COMBINE`/`DOT3`, hardware MSAA (`APPLE_framebuffer_multisample`, `EGL_SAMPLES`), `EGL_BUFFER_PRESERVED`, multi-threaded contexts, destination alpha (`EGL_ALPHA_SIZE` 8), paletted & PVRTC textures, `glDrawTexOES`, two-sided lighting, and software-backend stencil (`be_sw`; MBX Lite silicon omits hardware stencil).
- `be_mbx.c` emits native MBX Tile Accelerator streams and submits frames via the `apple-mbx` DRM render node.
- Exports `libn72mbxmem.a` for direct zero-copy contiguous buffer/blit acceleration in `n72-ui` and `n72-browser`.
