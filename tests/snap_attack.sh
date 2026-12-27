#!/bin/bash
# v-snap for real, on loop disks with a small system inside, while everything goes wrong (1.4.1): power cuts and a closed
# window in the middle of a restore, a disk added after the snapshot, folders with hostile names, a store prepared by
# someone else. After every cut the first entry of the boot menu must still have its kernel and its modules.
#   as root:   bash tests/snap_attack.sh build/v-snap ROOT      ROOT: a small Debian system in a folder (debootstrap
#                                                              --variant=minbase --include=rsync,python3-pexpect trixie)
# v-snap of 1.4 fails: with the window closed at the wrong moment no kernel is left.
set -u
VS=$(realpath -e "${1:?usage: snap_attack.sh PATH/TO/v-snap ROOT}"); BASE=$(realpath -e "${2:?ROOT missing}")
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 2; }
T=$(mktemp -d /var/tmp/snap-attack.XXXXXX); R=$T/r; fail=0
ok()  { echo "  ok: $1"; }
bad() { echo "  FAILED: $1"; fail=1; }
end() { umount -R "$R" 2>/dev/null || umount -Rl "$R"; for i in "$T"/*.img; do losetup -j "$i" | cut -d: -f1 | xargs -r losetup -d; done 2>/dev/null; rm -rf "$T"; }
trap end EXIT
mk() { truncate -s "$2" "$T/$1.img"; mkfs.ext4 -q "$T/$1.img"; mkdir -p "$3"; mount -o loop "$T/$1.img" "$3"; }
mk root 1500M "$R"; cp -a "$BASE/." "$R/"; mk boot 200M "$R/boot"; mk home 900M "$R/home"
K1=6.1-one; K2=6.2-two
mkdir -p "$R/boot/grub" "$R/usr/lib/modules/$K1" "$R/home/u"; echo k > "$R/boot/vmlinuz-$K1"; echo i > "$R/boot/initrd.img-$K1"; echo m > "$R/usr/lib/modules/$K1/a.ko"
printf '#!/bin/sh\nls /boot | grep vmlinuz | sort -rV > /boot/grub/menu\n' > "$R/usr/sbin/update-grub"; chmod 755 "$R/usr/sbin/update-grub"
sed 's/^on_encrypted() .*/on_encrypted() { return 0; }/' "$VS" > "$R/usr/local/bin/v-snap"; chmod 755 "$R/usr/local/bin/v-snap"   # loop disks are not encrypted
mount -t proc p "$R/proc"; mount --rbind /dev "$R/dev"; mount --rbind /sys "$R/sys"; mount -t tmpfs t "$R/run"; mount -t tmpfs t "$R/tmp"
snap() { printf "$1" | chroot "$R" /usr/local/bin/v-snap 2>&1; }
damage() {      # a different kernel, 1500 more files, a broken passwd
    rm -rf "${R:?}"/boot/*"${K1:?}" "${R:?}/usr/lib/modules/$K1"; echo k > "$R/boot/vmlinuz-$K2"; mkdir -p "$R/usr/lib/modules/$K2"; echo m > "$R/usr/lib/modules/$K2/a.ko"
    for i in $(seq 1500); do echo "$i" > "$R/usr/share/x$i"; done; echo broken > "$R/etc/passwd"; chroot "$R" update-grub; }
starts() {      # does the menu have an entry whose kernel exists, and does that kernel have its modules?
    local k; while read -r k; do [ -e "$R/boot/$k" ] && { [ -e "$R/usr/lib/modules/${k#vmlinuz-}/a.ko" ]; return; }; done < "$R/boot/grub/menu"; return 1; }
whole() { grep -q '^root:' "$R/etc/passwd" && [ -e "$R/boot/vmlinuz-$K1" ] && [ -e "$R/usr/lib/modules/$K1/a.ko" ] && ! ls "$R"/usr/share/x1 "$R/boot/vmlinuz-$K2" >/dev/null 2>&1; }

snap '\n1\n6\n' | grep -q '✓' && ok "system snapshot" || bad "system snapshot"
mk data 60M "$R/data"; echo photo > "$R/data/photo"
cuts=0; dead=0
for d in 0.05 0.1 0.15 0.2 0.25 0.3 0.35 0.4 0.5 0.7 1; do
    damage; cuts=$((cuts + 1)); printf '\n5\n1\nRESTORE\n6\n' | setsid chroot "$R" /usr/local/bin/v-snap >/dev/null 2>&1 &
    sleep "$d"; pkill -KILL -x v-snap; pkill -KILL -f 'rsync -aHAX'; sleep 0.3; starts || { dead=$((dead + 1)); echo "    cut after $d s: no kernel that can start"; }
done 2>/dev/null
[ $dead -eq 0 ] && ok "$cuts power cuts during a restore: a kernel with its modules every time" || bad "$dead of $cuts power cuts leave nothing to start"
snap '\n5\n1\nRESTORE\n6\n' >/dev/null; whole && ok "the restore done again after the cuts puts everything back" || bad "the restore after the cuts is not complete"
damage
python3 - "$R" <<'P'
import pexpect, sys, time
c = pexpect.spawn("chroot", [sys.argv[1], "/usr/local/bin/v-snap"], encoding="latin1", timeout=20)
for wait, send in (("full path:", "\r"), ("option", "5\r"), (r"cancel\)", "1\r"), ("RESTORE to", "RESTORE\r")): c.expect(wait); c.send(send)
time.sleep(0.15); c.close(force=False)
P
for _ in $(seq 60); do pgrep -f 'rsync -aHAX' >/dev/null || break; sleep 0.5; done; sleep 2
whole && ok "window closed during a restore: it finishes by itself" || bad "window closed during a restore: the system is left halfway"
[ "$(cat "$R/data/photo" 2>/dev/null)" = photo ] && ok "a disk added after the snapshot is not touched" || bad "a disk added after the snapshot was emptied"

H=$R/home/u; mkdir -p "$H/a b" "$H/-rf" "$H/\$(touch PWNED)" "$H/new
line" "$H/*" "$H/;reboot"; echo 1 > "$H/-rf/f"; echo 2 > "$H/*/f"; ln -s /etc/shadow "$H/shadow"; chown -R 1000:1000 "$H"
snap '\n2\n/home/u\n6\n' >/dev/null; S=$(find "$R/home" -maxdepth 4 -type d -name 'dir-snap-u-*' 2>/dev/null | tail -1)
[ -n "$S" ] && diff -r --no-dereference "$H" "$S" >/dev/null && ok "folder with hostile names: identical copy" || bad "folder with hostile names"
for d in '/home/u/$(touch PWNED)' '/home/u/;reboot' '/home/u/-rf' '-rf' '/home/u/shadow'; do printf '\n2\n%s\n6\n' "$d" | chroot "$R" /usr/local/bin/v-snap >/dev/null 2>&1; done
[ -z "$(find "$R" -xdev -name PWNED)$(find "$R/home" -name PWNED)" ] && ok "no name is run as a command" || bad "a folder name was run as a command"
mkdir "$R/srv/s"; ln -s /etc "$R/srv/s/.vaevictis-snapshots"; printf '6\n' | chroot "$R" /usr/local/bin/v-snap /srv/s 2>&1 | grep -q Refused && ok "store that is a link to /etc: refused" || bad "store that is a link to /etc accepted"
exit $fail
