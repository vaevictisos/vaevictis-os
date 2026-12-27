#!/usr/bin/env python3
"""
The installer's questions about partitions, with random disks and nonsense answers (1.4.1): "08", numbers with 20 digits,
negative ones, words, mount points that must be refused. The real questions are taken from the installer; the layout is
then written with the real parted on an empty file. Every accepted layout must have one root partition, as large as the
system needs, no overlaps, the sizes that were asked, and end inside the disk.

    python3 tests/installer_layout.py build/vaevictis_install.sh [HOW_MANY]            needs parted, not root

With the installer of 1.4 this fails: "08" as a size left the system without a root partition, after erasing the disk.
"""
import collections, os, random, re, subprocess, sys, tempfile

text = open(sys.argv[1], encoding="utf-8").read()
many = int(sys.argv[2]) if len(sys.argv) > 2 else 500


def cut(a, b):
    i = text.index(a)
    return text[i:text.index(b, i)]


code = (r'''set -Eeuo pipefail
log() { :; }; warn() { :; }; die() { echo "REFUSED $*"; exit 7; }
ENC=$E; EFI_MODE=$U; DISK=$IMG; DISK_MIB=$(( $(stat -c %s "$IMG") / 1048576 )); REST_MIB=0
''' + cut("read_uint() {", "# With encryption on, every partition except") + cut("declare -a P_MNT", "# ------")
        + re.sub(r"SYS_MIB=\$\(du [^\n]*", "SYS_MIB=$SYS",
                 cut("# Every size is checked against", "# ---------------------------------------------------------------- user\n"))
        + cut('parted -s "$DISK" mklabel gpt', 'partprobe "$DISK"')
        + r'''
for i in "${!P_MNT[@]}"; do echo "PART ${P_MNT[$i]} ${P_SIZE[$i]}"; done; echo COMPLETE
''')
points = ["/data", "/srv", "/home", "/var", "/data/", "/a/b", "/tmp", "/data/x", "data", "/..", "/.x", "/home/u", "/-x",
          "/opt", "/usr", "/"]
seen = collections.Counter()
with tempfile.TemporaryDirectory() as tmp:
    for k in range(many):
        r = random.Random(k); img = tmp + "/disk"
        if os.path.exists(img): os.unlink(img)
        system = r.choice([5400, 3000, 9000, 800])
        need = (system + system // 10 + 2048 + 1023) // 1024 * 1024
        mib = r.choice([need + r.randint(-3000, 3000), need + 1126 + r.randint(-3, 60), r.randint(4000, 40000),
                        r.randint(40000, 4000000), need + 102, need + 103, need + 1126, need + 1127])
        size = max(mib, 2) * 1048576 + r.choice([0, 512, 1048575])
        with open(img, "wb") as fh: fh.truncate(size)

        def number():
            return r.choice(["", "", "", "0", "1", "5", "10", "20", "50", "99999999", "-1", "abc", "07", "08", "1e3", "512",
                             "2048", "100", "99", str(r.randint(1, 60)), "18446744073709551617", " 5 ", "5G", "$(id)", "none"])
        answers = [r.choice([number(), number(), r.choice(["y", "n", "yes", "", "Y"]), r.choice(points),
                             r.choice(["ext4", "xfs", "btrfs", "zfs", ""])]) for _ in range(120)]
        p = subprocess.run(["bash", "-c", code], input="\n".join(answers) + "\n", capture_output=True, text=True, timeout=60,
                           env=dict(PATH="/usr/sbin:/usr/bin:/sbin:/bin", IMG=img, E=str(r.randint(0, 1)),
                                    U=str(r.randint(0, 1)), SYS=str(system)))
        if "REFUSED" in p.stdout: seen["refused with a message"] += 1; continue
        if "COMPLETE" not in p.stdout and "error" not in p.stderr: seen["ran out of answers"] += 1; continue
        want = [ln.split()[1:] for ln in p.stdout.splitlines() if ln.startswith("PART ")]
        out = subprocess.run(["parted", "-sm", img, "unit", "MiB", "print"], capture_output=True, text=True).stdout
        have = [ln.split(":") for ln in out.split("\n")[2:] if ln]
        bad = [] if p.returncode == 0 else [f"stopped: {p.stderr.strip()[-150:]}"]
        if len(have) != len(want): bad.append(f"{len(want)} asked, {len(have)} made")
        end = 0.0
        for (mnt, asked), h in zip(want, have):
            a, b = float(h[1][:-3]), float(h[2][:-3]); real = b - a
            if a < end - .01: bad.append("overlap")
            end = b
            if int(asked) and abs(real - int(asked)) > 1.01: bad.append(f"{mnt}: asked {asked}, got {real}")
            if mnt == "/" and real < need - 2: bad.append(f"/ is {real} MiB, the system needs {need}")
            if mnt not in ("-", "swap") and real < 100: bad.append(f"{mnt}: only {real} MiB")
        names = [m for m, _ in want]
        if names.count("/") != 1: bad.append("no root partition")
        if len(set(names)) != len(names): bad.append("the same mount point twice")
        if end > size / 1048576: bad.append("past the end of the disk")
        seen["WRONG" if bad else "right"] += 1
        if bad: print(f"disk {k} ({mib} MiB): {bad} {want}")
print("installer layout:", ", ".join(f"{n} {w}" for w, n in seen.items()))
sys.exit(1 if seen["WRONG"] or not seen["right"] else 0)
