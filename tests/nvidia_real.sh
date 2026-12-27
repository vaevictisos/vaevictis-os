#!/bin/bash
# vv-nvidia on a real NVIDIA card. It only looks: it changes nothing (apart from "apt-get update"). It understands by itself
# where you are, and says what to do next. Run it three times, each time after a restart:
#   sudo bash nvidia_real.sh      1. as installed   ->  sudo vv-nvidia install, restart
#   sudo bash nvidia_real.sh      2. with NVIDIA    ->  sudo vv-nvidia undo, restart
#   sudo bash nvidia_real.sh      3. back to nouveau
set -u
[ "$(id -u)" -eq 0 ] || { echo "run it with sudo"; exit 2; }
fail=0; ok() { echo "  ok: $1"; }; bad() { echo "  FAILED: $1"; fail=$((fail + 1)); }
t() { local what=$1; shift; if "$@" >/dev/null 2>&1; then ok "$what"; else bad "$what"; fi; }
no() { ! "$@"; }
card() { lspci -nnk -d 10de: | awk '/VGA|3D controller|Display/ {g = 1; next} /^[0-9a-f]/ {g = 0} g && /Kernel driver in use/ {print $NF}' | head -n 1; }
packages() { dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 2>/dev/null | awk '$1 == "ii" && $2 ~ /^(nvidia-|libnvidia-|glx-alternative-nvidia|xserver-xorg-video-nvidia)/ && $2 !~ /^nvidia-firmware/ {print $2}'; }
blocked() { grep -rqsE '^[[:space:]]*(blacklist|alias)[[:space:]]+nouveau' /etc/modprobe.d /usr/lib/modprobe.d /lib/modprobe.d; }
every_kernel() { local k; for k in /boot/vmlinuz-*; do find "/lib/modules/${k##*/vmlinuz-}" -name 'nvidia*.ko*' | grep . >/dev/null || return 1; done; }
screen() { local s; for s in $(loginctl list-sessions --no-legend | awk '{print $1}'); do [ "$(loginctl show-session "$s" -P Type)" = wayland ] && return 0; done; return 1; }
unlock() { local i; [ "$(findmnt -no SOURCE / | cut -c1-12)" = /dev/mapper/ ] || return 0; for i in /boot/initrd.img-*; do lsinitramfs "$i" 2>/dev/null | grep 'cryptroot/crypttab' >/dev/null || return 1; done; }
S=/etc/apt/sources.list.d/vaevictis-nvidia.sources; M=/etc/modprobe.d/vv-nvidia.conf; D=$(card); P=$(packages | wc -l); B=/var/lib/vv-nvidia-test
. /etc/os-release; echo "== $PRETTY_NAME, kernel $(uname -r)"; lspci -nn -d 10de: | grep -E 'VGA|3D|Display' | cut -c1-120 | sed 's/^/  /'
[ -n "$(lspci -d 10de: | grep -E 'VGA|3D|Display')" ] || { echo "no NVIDIA card here"; exit 2; }
echo "  driver in use: ${D:-none}, NVIDIA packages: $P"
t "the session runs on Wayland" screen
t "no service failed" test -z "$(systemctl --failed --no-legend --plain)"
t "every initramfs can open the encrypted disk" unlock
t "apt update works" apt-get update -qq
if [ "$P" -gt 0 ]; then
    echo "== with the NVIDIA driver"; mkdir -p $B; date > $B/installed
    t "the card uses the nvidia driver" test "$D" = nvidia
    t "nouveau is not loaded" no grep -q '^nouveau ' /proc/modules
    t "nvidia-smi sees the card" nvidia-smi
    t "the module is there for every kernel" every_kernel
    t "kernel modesetting is on" grep -qx Y /sys/module/nvidia_drm/parameters/modeset
    for s in nvidia-suspend nvidia-resume nvidia-hibernate; do t "$s is enabled" systemctl is-enabled --quiet $s; done
    n=$(journalctl -b -k --no-pager 2>/dev/null | grep -c 'NVRM: Xid'); t "no error of the card in the kernel log ($n)" test "$n" = 0
    nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2>/dev/null | sed 's/^/  /'
    next="suspend the PC once and wake it up, then:  sudo vv-nvidia undo  , restart, and run this again"
else
    [ -e $B/installed ] && echo "== back to the open driver" || echo "== as installed"
    t "the card uses nouveau" test "$D" = nouveau
    t "nothing keeps nouveau out" no blocked
    t "the apt source of vv-nvidia is not there" test ! -e $S
    t "the settings of vv-nvidia are not there" test ! -e $M
    if [ -e $B/installed ]; then next="finished: you can install the driver again if you want to keep it"
    else t "Secure Boot is off" no sh -c "vv-nvidia status | grep -q 'Secure Boot: ON'"; next="sudo vv-nvidia install  , restart, and run this again"; fi
fi
echo; [ $fail -eq 0 ] && echo "ALL OK. Next: $next" || echo "$fail FAILED: do not go on, send a photo of this screen"
exit $fail
