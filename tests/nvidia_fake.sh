#!/bin/bash
# vv-nvidia with everything that can go wrong during an install of the driver (1.4.1): another program's repository on the
# system, no network, dpkg that fails halfway, a kernel module that does not build, or not for the newest kernel. apt,
# dkms and the others are stand-ins in a throwaway copy of ROOT; no driver is installed. What the user must be told: after a
# failure halfway, NOT to restart; after a failure before that, that nothing changed, and no broken apt source left behind.
#   as root:   bash tests/nvidia_fake.sh build/vv-nvidia ROOT          (a real card and driver: only on a real PC)
set -u
NV=$(realpath -e "${1:?usage: nvidia_fake.sh PATH/TO/vv-nvidia ROOT}"); BASE=$(realpath -e "${2:?ROOT missing}")
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 2; }
W=$(mktemp -d /var/tmp/nvidia-fake.XXXXXX); mount -t tmpfs t "$W"; mkdir "$W/u" "$W/w" "$W/m"
mount -t overlay o -o "lowerdir=$BASE,upperdir=$W/u,workdir=$W/w" "$W/m" || exit 2; M=$W/m; fail=0
trap 'umount -Rl "$W"; rmdir "$W"' EXIT
install -m 755 "$NV" "$M/usr/local/sbin/vv-nvidia"; mount -t proc p "$M/proc"; mount -t tmpfs s "$M/sys"; mount --bind /dev "$M/dev"
s() { printf '#!/bin/bash\n%s\n' "$2" > "$M/usr/bin/$1"; chmod 755 "$M/usr/bin/$1"; }
rm -f "$M/etc/os-release" "$M/etc/apt/sources.list"; echo VERSION_CODENAME=trixie > "$M/etc/os-release"
mkdir -p "$M/usr/share/keyrings" "$M/usr/lib/systemd/system-sleep" "$M/etc/apt/sources.list.d"; echo x > "$M/usr/share/keyrings/debian-archive-keyring.gpg"
printf 'Types: deb\nURIs: https://deb.debian.org/debian\nSuites: trixie\nComponents: main contrib non-free-firmware\n' > "$M/etc/apt/sources.list.d/debian.sources"
SRC=/etc/apt/sources.list.d/vaevictis-nvidia.sources
s lspci 'echo "01:00.0 VGA compatible controller [0300]: NVIDIA Corporation GA104 [10de:2484]"'
s apt-get 'case "$*" in *update*) [ ! -e '$SRC' ] || grep -q "^URIs:.*debian.org/debian$" '$SRC' || { echo "E: 404 Not Found"; exit 100; }
  [ ! -e /nonet ] || exit 100 ;; *install*) [ ! -e /dpkgfails ] || { echo "E: Sub-process /usr/bin/dpkg returned an error code (1)"; exit 100; } ;; esac'
s dkms '[ -e /nomodule ] || echo "nvidia/550.163.01, 6.12.122+deb13-amd64, x86_64: installed"'
s systemctl '[ "$1" = is-enabled ] && echo enabled; exit 0'; s update-initramfs '[ ! -e /noinitramfs ]'; s lsinitramfs 'echo sbin/cryptsetup; echo cryptroot/crypttab'; s findmnt 'echo /dev/mapper/vv_root'
printf '#!/bin/sh\n' > "$M/usr/bin/nvidia-sleep.sh"; chmod 755 "$M/usr/bin/nvidia-sleep.sh"; cp -p "$M/usr/bin/nvidia-sleep.sh" "$M/usr/lib/systemd/system-sleep/nvidia"
ko() { echo "$M/lib/modules/6.12.$1+deb13-amd64/updates/dkms/nvidia-current.ko.xz"; }
for k in 100 122; do echo k > "$M/boot/vmlinuz-6.12.$k+deb13-amd64"; mkdir -p "$(dirname "$(ko $k)")"; echo m > "$(ko $k)"; done
try() {     # try NAME ok|early|half
    local out rc got; out=$(echo YES | chroot "$M" /usr/local/sbin/vv-nvidia install 2>&1); rc=$?
    if echo "$out" | grep -q 'STOPPED HALFWAY. DO NOT RESTART'; then got=half; elif [ $rc -eq 0 ]; then got=ok; else got=early; fi
    [ $got = early ] && [ -e "$M$SRC" ] && got="early, and a broken apt source left behind"
    if [ "$got" = "$2" ]; then echo "  ok: $1 ($got)"; else echo "  FAILED: $1: expected $2, got $got (exit $rc)"; fail=1; fi
    rm -f "$M$SRC" "$M/etc/modprobe.d/vv-nvidia.conf"; }
try "everything works" ok
printf 'Types: deb\nURIs: https://repo.example.org/browser/\nSuites: stable\nComponents: main\n' > "$M/etc/apt/sources.list.d/browser.sources"
try "another program's repository comes first" ok
touch "$M/nonet"; try "no network" early; rm "$M/nonet"
touch "$M/dpkgfails"; try "dpkg fails halfway" half; rm "$M/dpkgfails"
touch "$M/nomodule"; try "the kernel module does not build" half; rm "$M/nomodule"
rm "$(ko 122)"; try "no module for the newest kernel" half; echo m > "$(ko 122)"
rm "$(ko 100)"; try "no module for an older kernel only" ok; echo m > "$(ko 100)"
touch "$M/noinitramfs"; try "the initramfs cannot be rebuilt" half
exit $fail
