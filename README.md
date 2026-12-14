# AOSP Honeycomb 3.1 for PXA986 devices

Build scripts for two hobby ROMs that run **Honeycomb 3.1 (HMJ37) with the stock tablet UI** on
Marvell PXA986 hardware:

| Device | Codename | ROM |
|---|---|---|
| Samsung Galaxy Tab 3 Lite **SM-T110** | goyawifi | AOSP-HC3.1-SM-T110 (tested) |
| Samsung Galaxy S3 Mini VE **GT-I8200** | goldenve3g | AOSP-HC3.1-GT-I8200 (experimental) |

> **Just for fun.** This is a hobby project, made out of curiosity. It is not a daily driver,
> gets no security updates, and is not affiliated with Samsung, Google or the Android-x86
> project. Flash at your own risk.

This repository contains **only the build scripts and one small C source**: no firmware, no
Samsung or Google binaries. The ROMs are built from the five downloads listed below.

## How the ROM is put together

- **Userspace:** the GT-P7510 (Galaxy Tab 10.1) Google Experience 3.1 build. Tegra/Broadcom
  parts, factory apps and Samsung extras are removed:
  - keyboard, camera and account apps removed
  - TW_* sounds replaced with the AOSP sounds
  - wallpapers and the media-volume preview replaced with AOSP's, from Honeycomb x86 3.2.2
  - SystemUI's quick toggles, mini-apps tray and screenshot button shrunk to 0×0 in their
    binary XML layouts
- **Hardware layer:** taken from a working Honeycomb 3.2 port for the SM-T110:
  - Vivante GC1000 EGL/gralloc
  - Marvell audio HAL behind a C++ `AudioHardwareInterface` bridge
  - sensors and lights
  - SD8777 Wi-Fi via `hc_wifi.sh`
  - Bluetooth via a VHCI bridge
  - helper daemons for screen power, multitouch protocol B→A and the adb toggle
  - `libhcshim.so`, which provides the bionic/cutils symbols the Android 4.2 blobs expect
- **Fixes found while porting:**
  - **Bluetooth:** the P7510's bluetoothd sends an empty UUID list that crashes Samsung's
    BluetoothService, so the P6200 BlueZ build is used instead.
  - **DHCP:** 3.1 starts DHCP Gingerbread-style (`dhcpcd:wlan0`), so the ramdisk defines that
    service.
  - **Boot animation:** Samsung's SurfaceFlinger never stops `bootanim`, so init stops it.
  - **Density:** 3.1 has no phone UI, so density is the highest that keeps the "xlarge" screen
    class (T110 133, I8200 106).
- **GT-I8200:** the T110 build with:
  - the I8200 kernel, modules and `charger`
  - the I8200 sensor/audio blobs, adapted the same way (`libstdc++.so` → `libhcshim.so` in
    DT_NEEDED)
  - SD8787 firmware
  - boot scripts re-based on the I8200's own (three-way patch)
  - no screen rotation

## Inputs

| # | File | What |
|---|---|---|
| 1 | `P6200-to-T110.zip` | the Honeycomb 3.2 TouchWiz port for the SM-T110 (kernel, ramdisk, hardware layer) |
| 2 | `hc-3.1_ota-full_sam_tab_10.1.zip` | GT-P7510 HMJ37 Google Experience 3.1 |
| 3 | `SAMFW.COM_SM-T110_BTU_T110XXUANI7_fac.zip` | SM-T110 stock 4.2.2 |
| 4 | `SAMFW.COM_GT-I8200N_MST_I8200NXXUAOC1_fac.zip` | GT-I8200N stock 4.2.2 |
| 5 | `android-x86-3.2-RC2-eeepc.iso` | Honeycomb x86 3.2.2 (AOSP media) |

## Building

Requirements: Linux, `python3`, `unzip`, `tar`, `7z`, `patch`, the system `libogg`/`libvorbis`
(`libvorbisenc`, `libvorbisfile`), `readelf`, and an ARM bare-metal GCC for the camera stub
(e.g. AOSP's prebuilt `arm-eabi-4.8`).

```sh
./prepare_inputs.sh P6200-to-T110.zip hc-3.1_ota-full_sam_tab_10.1.zip \
    SAMFW.COM_SM-T110_BTU_T110XXUANI7_fac.zip SAMFW.COM_GT-I8200N_MST_I8200NXXUAOC1_fac.zip \
    android-x86-3.2-RC2-eeepc.iso
CC=/path/to/arm-eabi-4.8/bin/arm-eabi-gcc ./build.sh
```

The zips land in `release/`. The build is deterministic: the same inputs give byte-identical zips.

## Tools

| Script | Stage |
|---|---|
| `tools/merge.py` | P7510 `/system` minus Tegra/Samsung parts, plus the T110 hardware layer |
| `tools/configure.py` | build.prop, vold.fstab, feature list, EGL symlink |
| `tools/aospify.py` | AOSP sounds/wallpapers/media sample, SystemUI layout patches |
| `tools/ramdisk.py` | T110 boot.img (ramdisk edits done on the cpio entries) |
| `tools/overlay_i8200.py`, `tools/ramdisk_i8200.py` | GT-I8200 variant |
| `tools/package.py` | `system.tar` + `perms.sh` + TWRP shell installer (per-device check) |
| `tools/linkcheck.py` | static dynamic-link check (bionic linker rules) |
| `tools/axml.py`, `axmlpatch.py`, `arsc.py` | binary XML / resource table reading and in-place edits |
| `tools/silent_ogg.py` | silent Ogg Vorbis via libvorbisenc, verified by decoding |
| `tools/bootimg.py`, `simg2img.py` | boot.img unpack/repack, sparse image conversion |
| `tools/analysis/*` | helpers used while investigating (dex disassembler, vtable dump, …) |
| `src/camera_stub.c` | zero-camera `libcamera.so` (the 4.2 camera HAL can't serve Honeycomb) |

## Installing

Use TWRP. Back up first (on the I8200, back up **EFS** too). Then **Wipe > Format Data**,
install the zip and reboot. The first boot takes 3–5 minutes. Each installer only accepts the
device it was built for.

## Releases

GT-I8200 zips are on the [Releases](https://github.com/a3v9/honeycomb-pxa986/releases) page.
The published SM-T110 v8 zip predates the per-device installer check; rebuilding it with these
scripts gives the same ROM with an installer that only accepts the SM-T110.

## License

The scripts and `src/` are MIT-licensed (see `LICENSE`). That covers only this repository, not
the firmware the ROMs are built from.

## Credits

Google / AOSP (Honeycomb); Samsung (P7510, T110 and I8200 firmware); the Android-x86 project
(Honeycomb x86); the SM-T110 Honeycomb 3.2 port (PXA986 hardware layer).
