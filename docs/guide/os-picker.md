# Untethered OS Picker

On cold boot, [`n72-uboot-loader`](https://github.com/n72-linux/n72-uboot-loader) runs before `launchd` takes over iOS:

```
BootROM -> LLB -> iBoot (iOS 4.2.1 untether) -> PID 1 /usr/lib/kern_sploit
                                                        |
                                                        v
                                                /sbin/n72-picker
                                            /                      \
                            choice = Linux /                        \ choice = iOS (or Vol-)
                                          v                          v
                       kloader(u-boot.bin + fitImage)      execve("/sbin/punchd.real")
```

## Controls at Boot

When both `/kloader/u-boot.bin` and `/kloader/fitImage` are valid:

- **`Vol +` / `Vol -`**: Switch highlighted OS (`iOS 4.2.1` or `Alpine Linux`).
- **`Home` or `Power`**: Immediately boot the selected OS.
- **Hold `Vol -` at startup**: Force iOS 4.2.1 immediately without entering the countdown.
- **Auto-boot countdown**: Boots the configured `default` OS after `timeout` seconds.

## Configuration (`/kloader/boot.cfg`)

`/kloader/boot.cfg` (<= 512 bytes) is owned by `mobile:admin` (`0644`) so iOS **Settings -> OS Picker** (`N72Boot.bundle`) can update it without root privileges:

```ini
# N72 OS Picker settings
default=ios     # or: default=linux
timeout=5       # 0..30 seconds (0 disables auto-boot timeout)
```

## Safety Guarantees

- `kern_sploit` enforces clean fail-safe fallback to `/sbin/punchd.real` (stock iOS) if `/sbin/n72-picker` is missing, or if `u-boot.bin` / `fitImage` fail sanity checks (valid ARM branch header, absence of DFU-only `bootcmd=dfu`, presence of untethered `bootm 0x09000000`).
- DRAM does not retain contents across DFU reset.
