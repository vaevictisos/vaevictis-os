#!/bin/bash
# The two update packages on copies of every version VaeVictis shipped, and on systems that are not clean (1.4.1): tools
# changed, missing, replaced by a link or a folder, a link waiting where the package writes, the install killed at a random
# moment, no space left. No tool may ever be half written, no local change overwritten, no link followed.
#   as root:   packaging/tools/build.sh; packaging/hardening/build.sh; bash tests/packages_upgrade.sh ROOT
set -u
REPO=$(realpath -e "$(dirname "$0")/.."); BASE=$(realpath -e "${1:?usage: packages_upgrade.sh ROOT}"); fail=0
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 2; }
W=$(mktemp -d /var/tmp/packages.XXXXXX); mount -t tmpfs t "$W"; mkdir "$W/u" "$W/w" "$W/m"
mount -t overlay o -o "lowerdir=$BASE,upperdir=$W/u,workdir=$W/w" "$W/m" || exit 2; T=$W/m
mount -t proc p "$T/proc"; mount --bind /dev "$T/dev"; trap 'umount -Rl "$W"; rmdir "$W"' EXIT
cp "$REPO"/dist/vaevictis-tools_*_all.deb "$T/opt/tools.deb"; F=$(mktemp -p "$W")
files='vv-sandbox:usr/local/libexec:755 vv-vpn-helper:usr/local/libexec:755 vv-vpn:usr/local/bin:755
org.vaevictis.vpn.policy:usr/share/polkit-1/actions:644 v-snap:usr/local/bin:755 vv-panic:usr/local/bin:755
vv-panic-action:usr/local/libexec:755 vv-pdf:usr/local/lib/vaevictis:755 vv-nvidia:usr/local/sbin:755
linpaint:usr/local/lib/vaevictis:755 vv-welcome:usr/local/bin:755'; ALL=11
put() { local e n d m c; for e in $files; do IFS=: read -r n d m <<<"$e"; mkdir -p "$T/$d"; rm -rf "${T:?}/$d/$n"
        for c in "$n" "$n.py"; do git -C "$REPO" show "$1:build/$c" > "$F" 2>/dev/null && { install -m "$m" "$F" "$T/$d/$n"; break; }; done; done; }
new() { local e n d m c=0 s; for e in $files; do IFS=: read -r n d m <<<"$e"; s=$REPO/build/$n; [ -f "$s" ] || s=$s.py
        cmp -s "$T/$d/$n" "$s" 2>/dev/null && [ "$(stat -c %a:%U:%G "$T/$d/$n")" = "$m:root:root" ] && c=$((c + 1)); done; echo $c; }
torn() { local e n d m c x tag; for e in $files; do IFS=: read -r n d m <<<"$e"; x=0
         for c in "$REPO/build/$n" "$REPO/build/$n.py"; do cmp -s "$T/$d/$n" "$c" && x=1; done
         for c in "$n" "$n.py"; do git -C "$REPO" show "v1.4:build/$c" 2>/dev/null | cmp -s - "$T/$d/$n" && x=1; done; [ $x = 1 ] || echo "$n"; done; }
deb() { chroot "$T" dpkg --force-depends "$@" 2>&1; }
purge() { deb -P vaevictis-tools >/dev/null; }
is() { if [ "$2" = "$3" ]; then echo "  ok: $1"; else echo "  FAILED: $1: expected $3, got $2"; fail=1; fi; }
for v in v1.1 v1.2 v1.3 v1.3.1 v1.4; do put $v; deb -i /opt/tools.deb >/dev/null; is "from $v: every tool updated" "$(new)" $ALL; purge; done
put v1.4; echo '# mine' >> "$T/usr/local/bin/v-snap"; rm "$T/usr/local/bin/vv-panic"; mv "$T/usr/local/bin/vv-vpn" "$T/opt/target"
cp "$T/opt/target" "$F"; ln -s /opt/target "$T/usr/local/bin/vv-vpn"; rm "$T/usr/local/sbin/vv-nvidia"; mkdir "$T/usr/local/sbin/vv-nvidia"
deb -i /opt/tools.deb > "$W/log"; is "changed, missing, link, folder: the other tools updated" "$(new)" $((ALL - 4))
is "the changed copy is left alone" "$(tail -1 "$T/usr/local/bin/v-snap")" "# mine"
is "the target of the link is not touched" "$(cmp "$T/opt/target" "$F" && echo same)" same
is "each one is reported" "$(grep -cE 'left alone|not added' "$W/log")" 4; purge; rm -rf "$T/usr/local/sbin/vv-nvidia" "$T/usr/local/bin/vv-vpn"
put v1.4; echo shadow > "$T/opt/shadow"; ln -s /opt/shadow "$T/usr/local/bin/v-snap.vaevictis-new"; deb -i /opt/tools.deb >/dev/null
is "a link waiting at the temporary name is not followed" "$(cat "$T/opt/shadow") $(new)" "shadow $ALL"; purge
half=0; wrong=""; after=0
for _ in $(seq 12); do
    put v1.4; deb --unpack /opt/tools.deb >/dev/null; { deb --configure -a >/dev/null & sleep 0.$((RANDOM % 30 + 5)); pkill -9 -f vaevictis-tools.postinst; pkill -9 -x dpkg; wait; } 2>/dev/null
    [ "$(new)" -lt $ALL ] && half=$((half + 1)); wrong="$wrong$(torn)"; deb --configure -a >/dev/null; [ "$(new)" -eq $ALL ] && after=$((after + 1)); purge; done
is "killed 12 times ($half before the end): no tool half written" "$wrong" ""; is "and dpkg --configure -a finishes the work" $after 12
put v1.4; deb --unpack /opt/tools.deb >/dev/null; mkdir "$W/bin"; cp -a "$T/usr/local/bin/." "$W/bin/"; mount -t tmpfs -o size=$(( $(du -sk "$W/bin" | cut -f1) + 20 ))k t "$T/usr/local/bin"
cp -a "$W/bin/." "$T/usr/local/bin/"; dd if=/dev/zero of="$T/usr/local/bin/full" bs=1k count=900 2>/dev/null; deb --configure -a >/dev/null && r=accepted || r=refused
is "no space left: the install stops, and no tool is half written" "$r $(torn)" "refused "; umount "$T/usr/local/bin"; deb --configure -a >/dev/null; is "with space again it finishes" "$(new)" $ALL
exit $fail
