#!/bin/bash
# A small live system like the real ISO (live-boot, live-config, squashfs), with the installer, the VPN helper and the
# firewall of this repository, for the tests in this folder. It has no desktop: it runs the script on the disk with the
# serial number CMD and switches off. The same system, once installed, does the same at its first start.
#   as root:   bash tests/vm/live.sh ROOT OUT      ROOT: a throwaway system in a folder, it is changed. OUT: a folder
# ROOT needs: systemd-sysv udev dbus polkitd linux-image live-boot live-config initramfs-tools zstd cryptsetup-initramfs
#   grub2-common grub-pc-bin grub-efi-amd64-bin efibootmgr os-prober parted dosfstools xfsprogs btrfs-progs rsync
#   console-setup keyboard-configuration xkb-data tzdata sudo ssl-cert python3 iproute2 iputils-ping nftables
#   wireguard-tools openresolv bubblewrap xdg-user-dirs perl
# Without KVM, "COMPRESS=lz4" in ROOT/etc/initramfs-tools/conf.d/ makes the installs much faster.
set -euo pipefail
REPO=$(realpath -e "$(dirname "$0")/../.."); V=$(realpath -e "${1:?usage: live.sh ROOT OUT}"); OUT=$(realpath -m "${2:?OUT missing}")
[ "$(id -u)" -eq 0 ] && [ "$V" != / ] || { echo "run as root, with a ROOT that is not /"; exit 2; }
mkdir -p "$OUT" "$V/usr/local/bin" "$V/usr/local/sbin" "$V/usr/local/libexec" "$V/usr/share/vaevictis/grub-theme"
install -m 755 "$REPO/build/vaevictis_install.sh" "$V/usr/local/bin/"
install -m 755 "$REPO/build/vv-grub-password" "$REPO/build/vv-grub-theme" "$V/usr/local/sbin/"
install -m 755 "$REPO/build/vv-vpn-helper" "$REPO/build/vv-sandbox" "$V/usr/local/libexec/"
install -m 755 "$REPO/build/v-snap" "$V/usr/local/bin/"
printf 'desktop-color: "#000000"\ntitle-text: ""\n+ boot_menu { left=10%%; top=20%%; width=80%%; height=60%% }\n' > "$V/usr/share/vaevictis/grub-theme/theme.txt"
F=$(mktemp -d); mkdir "$F/etc"; echo 13 > "$F/etc/debian_version"; VV_CHROOT=$F VV_SKIP_CHROOT=1 "$REPO/build/vv-harden" >/dev/null
install -m 644 "$F/etc/nftables.conf" "$V/etc/nftables.conf"; mkdir -p "$V/etc/systemd/system/nftables.service.d" "$V/etc/systemd/system/sysinit.target.wants" "$V/etc/systemd/system/multi-user.target.wants"
install -m 644 "$F"/etc/systemd/system/nftables.service.d/*.conf "$V/etc/systemd/system/nftables.service.d/"; rm -rf "$F"
ln -sf /usr/lib/systemd/system/nftables.service "$V/etc/systemd/system/sysinit.target.wants/"
printf 'GRUB_DEFAULT=0\nGRUB_TIMEOUT=2\nGRUB_CMDLINE_LINUX_DEFAULT="quiet"\nGRUB_CMDLINE_LINUX="console=tty0 console=ttyS0,115200"\nGRUB_TERMINAL="console"\n' > "$V/etc/default/grub"
echo vaevictis > "$V/etc/hostname"; rm -f "$V/usr/sbin/policy-rc.d"
cat > "$V/usr/local/sbin/vm-test" <<'P'
#!/bin/bash
exec </dev/ttyS0 >/dev/ttyS0 2>&1; stty -echo -onlcr 2>/dev/null
echo "@@STARTED $(grep -ow boot=live /proc/cmdline || echo installed)"
D=$(readlink -f /dev/disk/by-id/virtio-CMD); [ -b "$D" ] && { mkdir -p /run/cmd; mount -o ro "$D" /run/cmd && bash /run/cmd/x.sh; }
echo "@@END"; sync; sleep 1; systemctl poweroff --force --force
P
chmod 755 "$V/usr/local/sbin/vm-test"
printf '[Unit]\nAfter=multi-user.target systemd-logind.service\n[Service]\nType=oneshot\nExecStart=/usr/local/sbin/vm-test\n' > "$V/etc/systemd/system/vm-test.service"
ln -sf ../vm-test.service "$V/etc/systemd/system/multi-user.target.wants/"; ln -sf /usr/lib/systemd/system/multi-user.target "$V/etc/systemd/system/default.target"
for s in serial-getty@ttyS0 getty@tty1; do ln -sf /dev/null "$V/etc/systemd/system/$s.service"; done
D=$(mktemp -d -p "$OUT"); mkdir "$D/live"; mksquashfs "$V" "$D/live/filesystem.squashfs" -comp zstd -Xcompression-level 3 -noappend -quiet -no-progress
rm -f "$OUT/live.iso"; xorriso -as mkisofs -quiet -V VAEVICTIS -o "$OUT/live.iso" "$D"; rm -rf "$D"
cp -L "$V/vmlinuz" "$OUT/vmlinuz" 2>/dev/null || cp "$(ls "$V"/boot/vmlinuz-* | tail -1)" "$OUT/vmlinuz"; cp "$(ls "$V"/boot/initrd.img-* | tail -1)" "$OUT/initrd"
ls -l "$OUT"
