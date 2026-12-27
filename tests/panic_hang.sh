#!/bin/bash
# The Panic button must switch the PC off also when a disk no longer answers, a network command never returns, or the
# window that started it is closed (1.4.1). A real file system on a loop disk is frozen (its FUSE daemon is stopped); the
# last step (sysrq, poweroff) is replaced by a message, the rest is the program as it is. 1.4 hangs here for ever.
#   as root, with bindfs:   bash tests/panic_hang.sh build/vv-panic-action
set -u
A=$(realpath -e "${1:?usage: panic_hang.sh PATH/TO/vv-panic-action}"); [ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 2; }
D=$(mktemp -d); mkdir "$D/src" "$D/f" "$D/m" "$D/bin"; truncate -s 64M "$D/src/img"
bindfs "$D/src" "$D/f" && L=$(losetup -f --show "$D/f/img") && mkfs.ext4 -q "$L" && mount "$L" "$D/m" && sync || exit 2
B=$(pgrep -n bindfs)
D=$D python3 -c '
import os, re, sys
t = open(sys.argv[1]).read(); d = os.environ["D"]
t = t.replace("PATH=/usr/sbin", "PATH=" + d + "/bin:/usr/sbin", 1)
t = re.sub(r"(?m)^    echo 128 > /proc/sys.*$", "    :", t)
t, n = re.subn(r"(?m)^    echo o > /proc.*$", "    echo off > " + d + "/off; exit 0", t)
assert n == 1, "the power-off line was not found"; print(t)' "$A" > "$D/p" || exit 2
fail=0
result() { if [ -e "$D/off" ]; then echo "  $1: switched off"; else echo "  $1: STILL ON after $2 s"; fail=1; fi; rm -f "$D/off"; }
for c in rfkill ip; do printf '#!/bin/sh\nexit 0\n' > "$D/bin/$c"; done; chmod +x "$D"/bin/*
dd if=/dev/zero of="$D/m/big" bs=1M count=20 status=none; kill -STOP "$B"
sh "$D/p" >/dev/null 2>&1 & p=$!; sleep 9; result "a disk that does not answer" 9; kill -CONT "$B"; wait $p 2>/dev/null; rm -f "$D/off"
printf '#!/bin/sh\ntrap "" TERM\nsleep 30\n' > "$D/bin/ip"
sh "$D/p" >/dev/null 2>&1 & p=$!; sleep 0.5; kill -HUP $p; kill -TERM $p; sleep 8
result "a network command that never returns, and the window closed" 8
kill -9 $p 2>/dev/null; pkill -f "$D/bin/ip"; umount "$D/m"; losetup -d "$L"; umount "$D/f"; rm -rf "$D"; exit $fail
