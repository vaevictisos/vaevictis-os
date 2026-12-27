#!/bin/bash
# Inside a virtual machine where VaeVictis has just been installed (with disk encryption): the tests that need the real
# system. It breaks the system on purpose and repairs it, and at the end it takes over the network: ONLY in a throwaway
# virtual machine, then restart it: it must start.
#   on the PC:   cp tests/sandbox_homes.py tests/sandbox_race.sh tests/vm/vpn_real.py tests/vm/installed.sh ~/prova/
#                cd ~/prova && python3 -m http.server 8765 --bind 127.0.0.1
#   in the VM:   curl -O 10.0.2.2:8765/installed.sh && sudo bash installed.sh
set -u
[ "$(id -u)" -eq 0 ] && systemd-detect-virt --vm --quiet || { echo "only as root (sudo), and only in a throwaway virtual machine"; exit 2; }
U=${SUDO_USER:-$(awk -F: '$3>=1000 && $3<60000 {print $1; exit}' /etc/passwd)}; H=$(getent passwd "$U" | cut -d: -f6); SRC=${1:-10.0.2.2:8765}; fail=0
D=/opt/vv-tests; mkdir -p $D; cd $D || exit 2
for f in sandbox_homes.py sandbox_race.sh vpn_real.py; do [ -f "/run/cmd/$f" ] && cp "/run/cmd/$f" . || curl -fsSO "$SRC/$f" || { echo "cannot get $f from $SRC"; exit 2; }; done; chmod 755 $D $D/*
ok() { echo "  ok: $1"; }
bad() { echo "  FAILED: $1"; fail=$((fail + 1)); }
is() { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1 (expected $3, got $2)"; fi; }

echo "== the system as installed"
. /etc/os-release; echo "  $PRETTY_NAME, kernel $(uname -r), bubblewrap $(bwrap --version | cut -d' ' -f2), $(nft --version)"
is "services that failed" "$(systemctl --failed --no-legend --plain | wc -l)" 0
if [ -d /usr/lib/vaevictis-tools ]; then
    n=0; for f in vv-sandbox:usr/local/libexec vv-vpn-helper:usr/local/libexec vv-vpn:usr/local/bin v-snap:usr/local/bin vv-panic-action:usr/local/libexec vv-nvidia:usr/local/sbin vv-welcome:usr/local/bin; do
        cmp -s "/usr/lib/vaevictis-tools/${f%%:*}" "/${f#*:}/${f%%:*}" || { n=$((n + 1)); echo "    different: ${f%%:*}"; }; done
    is "tools that are not the ones of the package" $n 0
fi
is "root has no password" "$(awk -F: '$1=="root"{print $2}' /etc/shadow)" '*'
is "firewall: what a restart removes" "$(systemctl show -P ExecStop nftables.service | grep -o 'argv\[\]=[^;]*' | sed 's/ *$//')" "argv[]=/usr/sbin/nft delete table inet vv_filter"
nft add table inet someone_else; systemctl try-restart nftables; nft list table inet someone_else >/dev/null 2>&1 && ok "after a restart of the firewall the rules of others are still there" || bad "a restart of the firewall deletes the rules of others"
nft delete table inet someone_else 2>/dev/null; nft list table inet vv_filter >/dev/null 2>&1 && ok "and its own are there" || bad "the firewall is not loaded after a restart"
if command -v efibootmgr >/dev/null && [ -d /sys/firmware/efi ]; then echo "  firmware entries:"; efibootmgr | grep -i vaevictis | cut -c1-110 | sed 's/^/    /'; fi

echo "== the sandbox, with a hostile program inside (a few minutes)"
R=/run/user/$(id -u "$U"); [ -d "$R" ] || { mkdir -p "$R"; chown "$U" "$R"; chmod 700 "$R"; }
as() { runuser -u "$U" -- env HOME="$H" XDG_RUNTIME_DIR="$R" PATH=/usr/bin:/bin "$@"; }
as python3 $D/sandbox_homes.py /usr/local/libexec/vv-sandbox "${HOMES:-300}" | cut -c1-300 | sed 's/^/  /'; [ "${PIPESTATUS[0]}" -eq 0 ] && ok "no hole found" || bad "the sandbox has a hole"
if command -v gcc >/dev/null; then as bash $D/sandbox_race.sh /usr/local/libexec/vv-sandbox | sed 's/^/  /'; [ "${PIPESTATUS[0]}" -eq 0 ] || bad "the race was won"; fi

echo "== v-snap: a snapshot, then the kernel and other files are deleted, then a restore"
K=$(uname -r); list() { (cd / && sha256sum boot/vmlinuz-* boot/initrd.img-* etc/passwd etc/fstab etc/crypttab etc/issue usr/bin/xdg-user-dir 2>/dev/null; find "/usr/lib/modules/$K" -type f | wc -l; ls /usr/share/vv-test-* 2>/dev/null | wc -l); }
before=$(list); printf '\n1\n6\n' | v-snap > /run/vv-snap.log 2>&1; grep -q '✓' /run/vv-snap.log && ok "snapshot taken" || { bad "snapshot"; tail -5 /run/vv-snap.log; }
if grep -q '✓' /run/vv-snap.log; then
    rm -rf /boot/vmlinuz-* /boot/initrd.img-* "/usr/lib/modules/$K" /usr/bin/xdg-user-dir; echo broken > /etc/issue; for i in $(seq 300); do echo "$i" > "/usr/share/vv-test-$i"; done
    N=$(printf '\n5\n\n6\n' | v-snap 2>/dev/null | grep -oE '^ *[0-9]+\) sys-snap-' | tail -1 | tr -dc 0-9)      # the last of the list: the one just taken
    printf '\n5\n%s\nRESTORE\n6\n' "$N" | v-snap > /run/vv-restore.log 2>&1; [ "$(list)" = "$before" ] && ok "everything is back, byte by byte" || { bad "after the restore something is different"; diff <(echo "$before") <(list) | head -5; tail -c 600 /run/vv-restore.log; }
fi

echo "== the VPN and its kill switch, with a real WireGuard (the network of this machine stops here)"
python3 $D/vpn_real.py; [ $? -eq 0 ] || true; [ "$(tail -1 /tmp/vpn-real.result 2>/dev/null)" = "0 failed" ] || bad "VPN tests"
echo; if [ $fail -eq 0 ]; then echo "ALL OK. Restart the machine: it must start."; else echo "$fail FAILED"; fi
echo "@@INSTALLED $fail failed"
