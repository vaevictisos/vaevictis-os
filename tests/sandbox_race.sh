#!/bin/bash
# A hostile program that still runs in one sandbox and can write in ~/Projects keeps swapping ~/Projects/foo with a link
# to ~/.config/autostart, while the user opens a file of that folder in another sandbox. If vv-sandbox checks the folder
# first and mounts it later by name, sometimes the link is what gets mounted, and autostart becomes writable (1.4.1).
#   bash tests/sandbox_race.sh build/vv-sandbox [TRIES]       as a normal user, with gcc and bubblewrap
set -u
SB=$(realpath -e "${1:?usage: sandbox_race.sh PATH/TO/vv-sandbox [TRIES]}"); N=${2:-60}
[ "$(id -u)" -ne 0 ] || { echo "run it as a normal user"; exit 2; }
H=$(mktemp -d "$HOME/sandbox-race.XXXXXX"); RT=$(mktemp -d "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/race.XXXXXX")
trap 'kill $P 2>/dev/null; rm -rf "$H" "$RT"' EXIT
P=""
mkdir -p "$H"/Projects/foo "$H"/.config/autostart; echo x > "$H/Projects/foo/a.pdf"; echo x > "$H/.config/autostart/a.pdf"
ln -s "$H/.config/autostart" "$H/Projects/bait"
export HOME=$H XDG_RUNTIME_DIR=$RT WAYLAND_DISPLAY=wayland-0
(cd "$RT" && python3 -c "import socket; socket.socket(socket.AF_UNIX).bind('wayland-0')")
printf '#!/bin/bash\nfor d in ~/Projects/foo ~/Projects/bait ~/.config/autostart; do echo x > $d/planted.desktop; done 2>/dev/null\n' > "$H/plant.sh"
chmod 755 "$H/plant.sh"
cat > "$H/swap.c" <<'C'
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <unistd.h>
int main(int c, char **v) {
    for (;;) { syscall(SYS_renameat2, AT_FDCWD, v[1], AT_FDCWD, v[2], 2); for (volatile int i = 0; i < atoi(v[3]); i++); }
}
C
gcc -o "$H/swap" "$H/swap.c" || exit 2
out=0
for pace in 2000 200000 3000000; do
    "$H/swap" "$H/Projects/foo" "$H/Projects/bait" $pace & P=$!
    for _ in $(seq "$N"); do
        bash "$SB" vv-pdf "$H/plant.sh" "$H/Projects/foo/a.pdf" >/dev/null 2>&1
        [ -e "$H/.config/autostart/planted.desktop" ] && { out=$((out + 1)); rm -f "$H/.config/autostart/planted.desktop"; }
    done
    { kill $P; wait $P; } 2>/dev/null
done
echo "sandbox race: $out escapes in $((N * 3)) starts"
[ "$out" -eq 0 ]
