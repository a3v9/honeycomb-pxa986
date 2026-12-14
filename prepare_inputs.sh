#!/bin/sh
# Unpack the five downloads into in/ (the layout build.sh expects). Needs: unzip, tar, 7z, python3.
#   $1 P6200-to-T110.zip                               (the Honeycomb 3.2 TouchWiz port for the T110)
#   $2 hc-3.1_ota-full_sam_tab_10.1.zip                (GT-P7510 HMJ37 Google Experience build)
#   $3 SAMFW.COM_SM-T110_BTU_T110XXUANI7_fac.zip        (SM-T110 stock 4.2.2)
#   $4 SAMFW.COM_GT-I8200N_MST_I8200NXXUAOC1_fac.zip    (GT-I8200N stock 4.2.2)
#   $5 android-x86-3.2-RC2-eeepc.iso                    (Honeycomb x86 3.2.2, AOSP sounds/wallpapers)
set -e
[ $# -eq 5 ] || { sed -n '2,8p' "$0"; exit 1; }
for f in "$@"; do [ -f "$f" ] || { echo "missing: $f"; exit 1; }; done
P6200=$(realpath "$1"); HC31=$(realpath "$2"); T110=$(realpath "$3"); I8200=$(realpath "$4"); X86=$(realpath "$5")
cd "$(dirname "$0")"; TOP=$(pwd)
mkdir -p in/p6200 in/p6sys in/hc31 in/hcsys in/t110/sys in/i8200/sys in/x86/iso in/x86/sfs in/x86/sys

echo "== P6200-to-T110 port"
(cd in/p6200 && unzip -oq "$P6200" boot.img perms.sh system.tar && tar -xf system.tar -C ../p6sys)
echo "== P7510 Honeycomb 3.1"
(cd in/hc31 && unzip -oq "$HC31" system.tar && tar -xf system.tar -C ../hcsys)

stock() {   # $1 firmware zip, $2 out dir: boot.img + selected /system folders
    code=$(unzip -Z1 "$1" | grep '^CODE_')
    (cd "$2" && unzip -p "$1" "$code" | tar -xf - boot.img system.img)
    python3 -I "$TOP/tools/simg2img.py" "$2/system.img" "$2/system.raw" >/dev/null
    rm "$2/system.img"
    (cd "$2/sys" && 7z x -y ../system.raw lib bin etc usr vendor build.prop xbin >/dev/null)
    rm "$2/system.raw"
}
echo "== SM-T110 stock";   stock "$T110" in/t110
echo "== GT-I8200 stock";  stock "$I8200" in/i8200
echo "== Honeycomb x86"
(cd in/x86/iso && 7z x -y "$X86" system.sfs >/dev/null)
(cd in/x86/sfs && 7z x -y ../iso/system.sfs >/dev/null)
(cd in/x86/sys && 7z x -y ../sfs/system.img app framework media >/dev/null)
rm -f in/x86/iso/system.sfs in/x86/sfs/system.img
echo "inputs ready"
