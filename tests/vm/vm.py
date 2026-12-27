#!/usr/bin/env python3
"""
The installer and the VPN inside real virtual machines (QEMU, with or without KVM), driven through the serial console.

    bash tests/vm/live.sh ROOT OUT                 builds the small live system (see there)
    python3 tests/vm/vm.py OUT SCENARIO...         bios tools efi second again unplugged wrong vpn vpn6, or all

Needs qemu-system-x86, ovmf, xorriso, python3-pexpect and about 20 GB in OUT. Every scenario prints what the installed
system says about itself after a real start from its own disk, and ends with "ok" or "FAILED".
"""
import os, re, shutil, subprocess, sys, tempfile, time
import pexpect

HERE = os.path.dirname(os.path.realpath(__file__)); OUT = os.path.realpath(sys.argv[1])
CODE, VARS = "/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"
KVM = os.access("/dev/kvm", os.W_OK)
PW, LUKS = "p\u00e0ssword'\"\\$ `x` %s!", "Blue River 77 x"
failed = 0


def disk(name, size, bus="virtio"):
    path = f"{OUT}/{name}.img"
    if os.path.exists(path): os.unlink(path)
    subprocess.run(["truncate", "-s", size, path], check=True)
    return path, bus


def boot(name, disks, script, files=None, efi=False, live=True, luks=None, options="ipv6.disable=1", limit=3600):
    """Starts the live system or the first disk, answers the passphrase prompt, returns (how it ended, its output)."""
    d = tempfile.mkdtemp(dir=OUT)
    for k, v in {"x.sh": script, **(files or {})}.items():
        with open(f"{d}/{k}", "w", encoding="utf-8") as fh: fh.write(v)
    cmd = f"{OUT}/{name}.cmd"
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-R", "-o", cmd, d], check=True, stderr=subprocess.DEVNULL)
    shutil.rmtree(d)
    a = ["-accel", "kvm" if KVM else "tcg,thread=multi,tb-size=200", "-cpu", "host" if KVM else "max", "-smp", "2", "-m", "1500",
         "-display", "none", "-monitor", "none", "-serial", "stdio", "-no-reboot", "-nic", "none", "-device", "virtio-rng-pci"]
    if efi:
        if not os.path.exists(f"{OUT}/{efi}.vars"): shutil.copy(VARS, f"{OUT}/{efi}.vars")
        a += ["-machine", "q35", "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={CODE}",
              "-drive", f"if=pflash,format=raw,unit=1,file={OUT}/{efi}.vars"]
    for i, (path, bus) in enumerate(disks):
        dev = {"virtio": "virtio-blk-pci", "nvme": "nvme", "sata": "ide-hd"}[bus]
        a += ["-drive", f"file={path},format=raw,if=none,id=d{i},discard=unmap,cache=unsafe",
              "-device", f"{dev},drive=d{i},serial=DISK{i}" + ("" if live else f",bootindex={i + 1}")]
    a += ["-drive", f"file={cmd},format=raw,if=none,id=c,readonly=on", "-device", "virtio-blk-pci,drive=c,serial=CMD"]
    if live:
        a += ["-drive", f"file={OUT}/live.iso,format=raw,if=none,id=l,readonly=on", "-device", "virtio-blk-pci,drive=l,serial=LIVE",
              "-kernel", OUT + "/vmlinuz", "-initrd", OUT + "/initrd",
              "-append", "boot=live components console=ttyS0,115200 quiet systemd.show_status=0 " + options]
    p = pexpect.spawn("qemu-system-x86_64", a, timeout=limit, maxread=65536)
    with open(f"{OUT}/{name}.log", "wb") as log:
        p.logfile_read = log; tries = 0
        while True:
            i = p.expect([rb"@@END", pexpect.EOF, pexpect.TIMEOUT, rb"Please unlock disk [^\r\n]*:",
                          rb"emergency mode|Kernel panic|\(initramfs\)|rescue mode"])
            if i == 3:
                tries += 1
                if luks and tries < 4: time.sleep(.5); p.sendline(luks); continue
            how = ("ok", "switched off early", "TIMEOUT", "asks for a passphrase", "does not start")[i]; break
        if i == 0: p.expect([pexpect.EOF, pexpect.TIMEOUT], timeout=30)
        p.terminate(force=True)
    with open(f"{OUT}/{name}.log", "rb") as fh:
        return how, fh.read().decode("utf-8", "replace").replace("\r", "")


def answers(disk, efi, enc, swap="", root="", extra=(), home="", user="anna-2", host="", harden="", tail=()):
    a = [disk, "it", "y", "", "qwaz ym 159", host, harden, "y" if enc else "n"] + ([""] if efi else []) + [swap, root]
    if root != "0":
        for m, size, fs in extra: a += ["y", m, size, fs]
        a += ["n", home]
    a += [user, PW, PW] + ([LUKS, LUKS] if enc else []) + ["boot menu", "boot menu", "YES", *tail]
    return "\n".join(a) + "\n"


INSTALL = """%s
/usr/local/bin/vaevictis_install.sh < /run/cmd/a 2>&1 | tr '\\r' '\\n' | grep -vE '^ +[0-9,]+ +[0-9]+%%'; echo "@@EXIT ${PIPESTATUS[0]}"
%s
"""
CHECK = """echo "@@CHECK"; findmnt -rno TARGET,SOURCE,FSTYPE,OPTIONS -t ext4,xfs,btrfs,vfat; echo "swap: $(swapon --show=NAME --noheadings | tr '\\n' ' ')"
echo "failed: $(systemctl --failed --no-legend --plain | awk '{print $1}' | tr '\\n' ' ')"; U=$(awk -F: '$3>=1000&&$3<60000{print $1}' /etc/passwd | tr '\\n' ' '); echo "users: $U"
echo "root: $(awk -F: '$1=="root"{print $2}' /etc/shadow)"; H=$(awk -F: -v u="${U% }" '$1==u{print $2}' /etc/shadow); echo "password: $(perl -e 'print crypt($ARGV[0],$ARGV[1]) eq $ARGV[1] ? "right" : "WRONG"' "$(cat /run/cmd/pw)" "$H")"
echo "live leftovers: $(ls /etc/sudoers.d /usr/share/polkit-1/rules.d /etc/polkit-1/rules.d 2>/dev/null | grep -c live) $(dpkg -l | grep -c '^ii.*live-')"
echo "tz $(cat /etc/timezone) $(grep LAYOUT /etc/default/keyboard) host $(hostname)"; cat /proc/cmdline
"""


def verdict(name, text, wanted, unwanted=()):
    global failed
    missing = [w for w in wanted if not re.search(w, text, re.M)] + [f"(must not be there) {u}" for u in unwanted if re.search(u, text, re.M)]
    failed += bool(missing)
    print(f"{name}: {'FAILED ' + str(missing) if missing else 'ok'}", flush=True)


def install_and_start(name, disks, ans, efi, luks, wanted, pre="", start=None):
    how, text = boot(name + "-install", disks, INSTALL % (pre, "true"), {"a": ans}, efi=efi)
    print(f"--- {name}: install: {how}"); verdict(name + " install", text, [r"^@@EXIT 0"])
    how, text = boot(name + "-start", start or disks, CHECK, {"pw": PW}, efi=efi, live=False, luks=luks, limit=900)
    print(text[text.find("@@CHECK"):text.find("@@END")] if "@@CHECK" in text else how)
    verdict(name + " start", text, [r"^@@CHECK", r"^failed: *$", r"^users: anna-2 *$", r"^root: \*$", r"^password: right",
                                    r"^live leftovers: 0 0", r"tz Europe/Rome XKBLAYOUT=.it"] + wanted)


def bios():          # old BIOS, SATA disk, encryption, everything on /, no swap, standard boot options
    d = [disk("bios", "6G", "sata")]
    install_and_start("bios", d, answers("/dev/sda", False, True, "0", "0", harden="n"), False, LUKS, [r"^/ /dev/mapper/vv_root ext4", r"^/boot /dev/sda2"])


def tools():         # after "bios": the tests of installed.sh on that system, then it must start again
    d = [(f"{OUT}/bios.img", "sata")]; files = {"pw": PW}
    for f in ("installed.sh", "vpn_real.py", "../sandbox_homes.py", "../sandbox_race.sh"):
        with open(f"{HERE}/{f}", encoding="utf-8") as fh: files[os.path.basename(f)] = fh.read()
    how, text = boot("tools", d, "HOMES=60 bash /run/cmd/installed.sh", files, live=False, luks=LUKS)
    print("\n".join(l for l in text.split("\n") if re.match("  |==|@@", l))); verdict("tools", text, [r"^@@INSTALLED 0 failed"])
    how, text = boot("tools-start", d, CHECK, files, live=False, luks=LUKS, limit=900)
    verdict("tools: it starts again", text, [r"^@@CHECK", r"^failed: *$", r"^users: anna-2 *$"])


def efi():           # UEFI, NVMe, encryption, /home, two more partitions, encrypted swap
    d = [disk("efi", "14G", "nvme")]
    a = answers("nvme0n1", True, True, "512", "4", [("/data", "1", "xfs"), ("/srv/data", "1", "btrfs")], host="pc-anna")
    install_and_start("efi", d, a, "pc", LUKS, [r"^/ /dev/mapper/vv_root ext4", r"^/home /dev/mapper/vv_c\d+ ext4 \S*nosuid", r"^/data /dev/mapper/vv_c\d+ xfs",
                      r"^/srv/data /dev/mapper/vv_c\d+(\[/\])? btrfs", r"^swap: /dev/(dm-|mapper)", r"host pc-anna", "slab_nomerge"])


def second():        # the same PC, another disk, no encryption: the first system must not be touched and must still start
    first = (f"{OUT}/efi.img", "nvme"); d = disk("second", "10G")
    a = answers("/dev/disk/by-id/virtio-DISK1", True, False, "256", "4", [("/tmp", "1", "ext4"), ("/var/log", "1", "ext4")], "none", tail=["n"])
    sum1 = subprocess.run(["sha256sum", first[0]], capture_output=True, text=True).stdout
    install_and_start("second", [first, d], a, "pc", None, [r"^/ /dev/vd\w\d ext4", r"^/tmp /dev", r"^/var/log /dev", r"^swap: /dev/vd"], start=[d])
    verdict("second: the first disk is the same, bit by bit", subprocess.run(["sha256sum", first[0]], capture_output=True, text=True).stdout, [re.escape(sum1.split()[0])])
    how, text = boot("second-first", [first], CHECK, {"pw": PW}, efi="pc", live=False, luks=LUKS, limit=900)
    verdict("second: the first system still starts", text, [r"^@@CHECK", r"^failed: *$", r"^users: anna-2 *$"])


def again():         # killed during the copy, then started again in the same live session on the same disk
    pre = """(/usr/local/bin/vaevictis_install.sh < /run/cmd/a >/tmp/first 2>&1) &
until grep -q "Copying the system" /tmp/first; do sleep 1; done; sleep 10; pkill -9 -f bin/vaevictis_install; pkill -9 rsync; sleep 1; lsblk"""
    install_and_start("again", [disk("again", "8G", "sata")], answers("/dev/sda", False, True, "0", "4"), False, LUKS, [r"^/home /dev/mapper/vv_c"], pre=pre)


def unplugged():     # window closed, Ctrl+C, disk unplugged during the copy: it says so, leaves nothing mounted, never says "complete"
    x = r"""sed '1s|.*|/dev/sda|' /run/cmd/a > /tmp/a.sda
go() { rm -f /tmp/log; ( setsid bash -c "/usr/local/bin/vaevictis_install.sh < $2 > /tmp/log 2>&1; echo EXIT \$? >> /tmp/log" ) &
  for i in $(seq 600); do grep -q "Copying the system" /tmp/log 2>/dev/null && break; sleep 1; done; sleep 8; eval "$3"; for i in $(seq 120); do grep -q '^EXIT' /tmp/log && break; sleep 1; done; sleep 2
  echo "CASE $1: $(grep -a '^EXIT' /tmp/log) complete=$(grep -ac 'INSTALLATION COMPLETE' /tmp/log) mounted=$(findmnt -rn | grep -c vaevictis-target) open=$(ls /dev/mapper | grep -c vv_) keys=$(ls /run/vv-keys 2>/dev/null | wc -l)"; }
go disk /tmp/a.sda 'echo 1 > /sys/block/sda/device/delete'
go hup /run/cmd/a 'pkill -HUP -f "^/bin/bash /usr/local/bin/vaevictis_install.sh"; pkill -HUP rsync'
go int /run/cmd/a 'pkill -INT -f "^/bin/bash /usr/local/bin/vaevictis_install.sh"; pkill -INT rsync'
"""
    how, text = boot("unplugged", [disk("unplugged", "8G"), disk("unplugged2", "8G", "sata")], x, {"a": answers("/dev/vda", False, True, "0", "4")})
    print("\n".join(l for l in text.split("\n") if l.startswith("CASE")))
    verdict("unplugged", text, [rf"^CASE {c}: EXIT [1-9]\d* complete=0 mounted=0 open=\d keys=0" for c in ("hup", "int", "disk")])


def wrong():         # disks that must be refused, answers that make no sense; nothing may be written before YES
    x = r"""parted -s /dev/vda mklabel gpt mkpart a 1MiB 1GiB mkpart b 1GiB 2GiB; udevadm settle; mkfs.ext4 -q -L VAEVICTIS /dev/vda1; L=$(readlink -f /dev/disk/by-id/virtio-LIVE)
t() { echo "CASE $1: $(printf '%b' "$2" | timeout 60 /usr/local/bin/vaevictis_install.sh 2>&1 | grep -aE 'ERROR|not a whole|does not exist|read-only|uses for itself|Invalid user' | head -1)"; }
t live "$L\n"; t part '/dev/vda1\n'; t none 'xyz\n'; t loop '/dev/loop0\n'; t label '/dev/vda\n'; t shell '$(reboot)\n'
umount /dev/vda1 2>/dev/null; wipefs -qa /dev/vda1; S=$(sha256sum < /dev/vda)
t backup "$(sed 's/^anna-2$/backup/' /run/cmd/a)\n"; t name "$(sed 's/^anna-2$/a;id/' /run/cmd/a)\n"; t no "$(sed 's/^YES$/yes/' /run/cmd/a)\n"; [ "$S" = "$(sha256sum < /dev/vda)" ] && echo "CASE same: yes"
"""
    how, text = boot("wrong", [disk("wrong", "8G")], x, {"a": answers("/dev/vda", False, False, "0", "4").replace("\\", "\\\\")})
    print("\n".join(l for l in text.split("\n") if l.startswith("CASE")))
    verdict("wrong", text, [r"^CASE live: .*(read-only|not a whole|running system|installation medium)", r"^CASE part: .*not a whole", r"^CASE none: .*does not exist", r"^CASE loop: .*not a whole",
                            r"^CASE label: .*VAEVICTIS", r"^CASE shell: .*does not exist", r"^CASE backup: .*uses for itself", r"^CASE name: .*Invalid", r"^CASE no: .*Aborted", r"^CASE same: yes"])


def vpn(options="ipv6.disable=1", name="vpn"):
    with open(HERE + "/vpn_real.py", encoding="utf-8") as fh: code = fh.read()
    how, text = boot(name, [], "python3 /run/cmd/vpn_real.py", {"vpn_real.py": code}, options=options, limit=3000)
    print("\n".join(l for l in text.split("\n") if l.startswith("  "))); verdict(name, text, [r"^@@VPN 0 failed"])


def vpn6(): vpn("", "vpn6")                                                     # with IPv6 switched on


for s in (("bios", "tools", "efi", "second", "again", "unplugged", "wrong", "vpn", "vpn6") if sys.argv[2:] == ["all"] else sys.argv[2:]):
    globals()[s]()
sys.exit(1 if failed else 0)
