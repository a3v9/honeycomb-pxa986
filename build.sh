#!/bin/sh
# Build both flashable zips from in/ (see prepare_inputs.sh) into release/.
# Needs python3, the system libvorbis/libogg (for the silent .ogg) and an ARM bare-metal GCC
# for the 30-line camera stub, e.g. AOSP's prebuilt arm-eabi-4.8: CC=/path/to/arm-eabi-gcc
set -e
cd "$(dirname "$0")"
CC=${CC:-toolchain/arm-eabi-4.8/bin/arm-eabi-gcc}
I8200_VERSION=${I8200_VERSION:-v1}       # the T110 version string lives in tools/configure.py
mkdir -p build work release

# zero-camera libcamera.so (Honeycomb's camera service cannot drive the 4.2 camera HAL)
$CC -O2 -mthumb -march=armv7-a -mfloat-abi=softfp -fPIC -shared -nostdlib \
    -Wl,-soname,libcamera.so -Wl,--hash-style=sysv -Wl,-z,max-page-size=4096 -Wl,-z,noexecstack \
    -o build/libcamera.so src/camera_stub.c
${CC%gcc}strip --strip-unneeded build/libcamera.so
python3 -I tools/silent_ogg.py build/silence.ogg 0.25

# --- SM-T110 ---
python3 -I tools/merge.py     in/hcsys/system in/p6sys work/out
python3 -I tools/configure.py work/out
python3 -I tools/aospify.py   work/out in/x86/sys build/silence.ogg
python3 -I tools/linkcheck.py work/out/system work/linkcheck-t110.json
python3 -I tools/ramdisk.py   in/p6200/boot.img work/boot-t110.img
V=$(sed -n 's/^ro.build.display.id=.* //p' work/out/system/build.prop)
python3 -I tools/package.py   work/out in/hc31/system.tar in/p6200/perms.sh work/boot-t110.img \
    release/AOSP-HC3.1-SM-T110-$V.zip t110

# --- GT-I8200 (built on top of the finished T110 tree) ---
python3 -I tools/overlay_i8200.py work/out work/out_i8200 in/i8200/sys "$I8200_VERSION"
python3 -I tools/linkcheck.py   work/out_i8200/system work/linkcheck-i8200.json
python3 -I tools/ramdisk_i8200.py in/p6200/boot.img in/t110/boot.img in/i8200/boot.img work/boot-i8200.img
python3 -I tools/package.py     work/out_i8200 in/hc31/system.tar in/p6200/perms.sh work/boot-i8200.img \
    release/AOSP-HC3.1-GT-I8200-$I8200_VERSION.zip i8200

(cd release && sha256sum *.zip)
