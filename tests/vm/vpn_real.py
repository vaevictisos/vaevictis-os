#!/usr/bin/env python3
"""
Inside the virtual machine (vm.py starts it): real WireGuard, the real wg-quick in its systemd sandbox, real nftables and
openresolv. A second network namespace plays the router: it is the VPN server and writes down EVERY packet that comes out
of the network card. Meanwhile a program keeps sending what a PC sends: DNS, UDP, TCP, multicast, sockets tied to the card.

It also runs in a virtual machine with VaeVictis installed, as root:   sudo python3 vpn_real.py
ONLY in a throwaway virtual machine: it takes over the network and /etc/resolv.conf. Restart it afterwards.
"""
import os, random, signal, socket, subprocess, sys, time

H = "/usr/local/libexec/vv-vpn-helper"; os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"; failed = 0
SNIFF = r'''
import socket, struct, time
s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)); s.bind(("lan0", 0)); f = open("/tmp/seen", "a", buffering=1)
while True:
    d, a = s.recvfrom(2048)
    et = struct.unpack("!H", d[12:14])[0]
    if a[2] == 4 or et == 0x806: continue            # sent by the router itself; ARP
    kind = "OUT %04x" % et
    if et == 0x800:
        h = 14 + (d[14] & 15) * 4; port = struct.unpack("!H", d[h + 2:h + 4])[0] if d[23] in (6, 17) else 0
        kind = "VPN" if (d[23], port) == (17, 51820) else "OUT %s proto %d port %d" % (socket.inet_ntoa(d[30:34]), d[23], port)
    f.write("%.3f %s\n" % (time.time(), kind))
'''
TALK = r'''
import socket, time
def udp(dst, port, tied=False, fam=socket.AF_INET):
    try:
        s = socket.socket(fam, socket.SOCK_DGRAM)
        if tied: s.setsockopt(1, 25, b"eth0")
        s.sendto(b"secret", (dst, port)); s.close()
    except OSError: pass
while True:
    udp("8.8.8.8", 5353); udp("10.9.0.1", 9999); udp("10.9.0.255", 137); udp("224.0.0.251", 5353); udp("9.9.9.9", 123, True)
    udp("fd77::1", 9999, fam=socket.AF_INET6); udp("2001:4860:4860::8888", 53, fam=socket.AF_INET6)
    try:
        for l in open("/etc/resolv.conf"):
            if l.startswith("nameserver"): udp(l.split()[1], 53)
        s = socket.socket(); s.setblocking(False); s.connect_ex(("1.1.1.1", 443)); s.close()
    except OSError: pass
    time.sleep(.02)
'''


if os.getuid() != 0 or subprocess.run(["systemd-detect-virt", "--vm", "--quiet"]).returncode != 0:
    sys.exit("only as root, and only in a throwaway virtual machine")


def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True)


def ok(what, good, more=""):
    global failed
    failed += not good
    print(f"  {'ok' if good else 'FAILED'}: {what} {'' if good else more}", flush=True)


def run(*a, data=None): return subprocess.run([H, *a], input=data, capture_output=True, text=True).returncode


def out(since): return sorted({l.split(" ", 1)[1] for l in open("/tmp/seen").read().split("\n")[:-1] if " OUT " in l and float(l.split()[0]) >= since})


def quiet(what, sec=4):
    t = time.time(); time.sleep(sec); o = out(t); ok(f"{what}: nothing leaves outside the tunnel", not o, str(o[:6]))


def dns(): return [l.split()[1] for l in open("/etc/resolv.conf") if l.startswith("nameserver")]


def rules(): return sh("nft list table inet vv_killswitch").returncode == 0


def flag(): return os.path.exists("/run/vv-vpn/killswitch")


def up(name="one"): return name in sh("wg show interfaces").stdout.split()


def ping(): return any(sh("ping -c1 -W2 10.2.0.1").returncode == 0 for _ in range(8))       # the first handshake can take a few seconds


def state(): return f"up={up()} rules={rules()} flag={flag()} dns={dns()}"


def clean():
    run("ks-off"); run("down", "one"); sh("ip link del one")


def key():
    p = sh("wg genkey").stdout.strip(); return p, sh(f"echo {p} | wg pubkey").stdout.strip()


(priv, pub), (spriv, spub) = key(), key()
open("/tmp/sk", "w").write(spriv); open("/etc/hosts", "a").write("10.9.0.1 server.test.example\n")
sh("systemctl stop NetworkManager; ip route flush default; ip -6 route flush default; ip link del eth0; for i in $(resolvconf -i); do resolvconf -d $i -f; done")   # the machine's own network
sh(f"""modprobe wireguard; ip netns add lan; ip link add eth0 type veth peer name lan0; ip link set lan0 netns lan; ip addr add 10.9.0.2/24 dev eth0
ip link set eth0 up; ip route add default via 10.9.0.1; ip netns exec lan sh -c "ip link set lo up; ip addr add 10.9.0.1/24 dev lan0; ip link set lan0 up; ip link add wgs type wireguard
wg set wgs private-key /tmp/sk listen-port 51820 peer {pub} allowed-ips 10.2.0.2/32; ip addr add 10.2.0.1/24 dev wgs; ip link set wgs up"
ip -6 addr add fd77::2/64 dev eth0 nodad; ip netns exec lan ip -6 addr add fd77::1/64 dev lan0 nodad; ip -6 route add default via fd77::1
ip -6 neigh replace fd77::1 lladdr $(ip netns exec lan cat /sys/class/net/lan0/address) dev eth0 nud permanent
rm -f /etc/resolv.conf; ln -s /run/resolvconf/resolv.conf /etc/resolv.conf; mkdir -p /run/resolvconf; echo nameserver 10.9.0.1 | resolvconf -a eth0""")
for n, c in (("sniff", SNIFF), ("talk", TALK)): open(f"/tmp/{n}.py", "w").write(c)
others = [subprocess.Popen(["ip", "netns", "exec", "lan", "python3", "/tmp/sniff.py"]), subprocess.Popen(["setpriv", "--reuid=65534", "python3", "/tmp/talk.py"])]
CONF = (f"[Interface]\nPrivateKey = {priv}\nAddress = 10.2.0.2/32, fd00::2/128\nDNS = 10.2.0.1\n\n[Peer]\nPublicKey = {spub}\n"
        "AllowedIPs = 0.0.0.0/0, ::/0\nEndpoint = %s:51820\n")
ok("import", run("import", "one", data=CONF % "10.9.0.1") == 0 and run("import", "byname", data=CONF % "server.test.example") == 0)
t = time.time(); time.sleep(3); n = len(out(t)); ok(f"without the VPN the recorder sees the traffic ({n} kinds)", n >= 5)
ok("connect with the kill switch", run("up", "one", "killswitch") == 0 and up() and ping() and dns() == ["10.2.0.1"], state()); quiet("connected")
sh("ip link del one"); quiet("the tunnel drops")
t = time.time(); ok("connect again while blocked", run("up", "one", "killswitch") == 0 and ping() and not out(t), str(out(t)))
sh("systemctl try-restart nftables"); ok("the nftables package is updated (service restarted): the kill switch is still there", rules(), state())
sh("systemctl reload nftables"); sh("ip link del one"); quiet("the tunnel drops after that")
clean(); ok("disconnected: DNS and rules as before", dns() == ["10.9.0.1"] and not rules() and not flag(), state())
ok("a server given by name", run("up", "byname", "killswitch") == 0 and ping()); sh("ip link del byname"); t = time.time()
ok("connect again by name while blocked, without asking any DNS", run("up", "byname", "killswitch") == 0 and ping() and not out(t), str(out(t)))
sh("ip link add eth1 type dummy; ip addr add 10.77.0.2/24 dev eth1; ip link set eth1 up; ip route add default via 10.77.0.1 dev eth1 metric 1")
a = sh("cat /sys/class/net/eth1/statistics/tx_packets").stdout; time.sleep(3); ok("another network card is plugged in: nothing leaves from it", a == sh("cat /sys/class/net/eth1/statistics/tx_packets").stdout)
sh("echo nameserver 10.77.0.1 | resolvconf -a eth1"); ok("and its DNS server does not replace the one of the VPN", dns() == ["10.2.0.1"], state()); sh("resolvconf -d eth1 -f")
sh("ip link del eth1"); run("down", "byname"); random.seed(1); bad = []
for i in range(16):
    clean(); p = subprocess.Popen([H, "up", "one"] + (["killswitch"] if i % 2 else []), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(random.uniform(.05, 3)); p.stdout.close(); p.stderr.close()
    if i % 3 == 0: p.send_signal(signal.SIGHUP); p.send_signal(signal.SIGTERM)
    p.wait()
    if up() != (dns() == ["10.2.0.1"]): bad.append(state())
ok("the window is closed while connecting, 16 times: never a tunnel with the DNS outside it", not bad, str(bad)); bad = []
for i in range(16):
    clean(); p = subprocess.Popen([H, "up", "one", "killswitch"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(random.uniform(.05, 3)); p.kill(); p.wait(); time.sleep(1); run("list"); t = time.time(); time.sleep(.5)
    if flag() != rules() or (flag() and out(t)): bad.append(state())
ok("killed at a random moment, 16 times: the window's \"kill switch on\" is always true", not bad, str(bad)); clean()
os.makedirs("/run/bait", exist_ok=True); os.chmod("/run/bait", 0o777); took = 0
poison = ["$(touch /run/bait/a)", "`touch /run/bait/b`", "; touch /run/bait/c", "| touch /run/bait/d", "\nPostUp = touch /run/bait/e", "\rPostUp = touch /run/bait/f",
          "\x0bPostUp=touch /run/bait/g", "\u2028PostUp=touch /run/bait/h", "\x00", "%s%n", "../../etc/shadow", '"', "\\", "\u0663", "a" * 300, "-h", "0.0.0.0/0,$(id>/run/bait/i)"]
for i in range(120):
    lines = (CONF % "10.9.0.1").split("\n")
    for _ in range(random.randint(1, 3)):
        j = random.randrange(len(lines)); v = random.choice(poison); k = lines[j].find("=") + 1
        lines[j] = random.choice([lines[j] + v, lines[j][:k] + " " + v + lines[j][k:], lines[j] + "\n" + v])
    sh("rm -f /etc/wireguard/z.conf")
    if subprocess.run([H, "import", "z"], input="\n".join(lines).encode("utf-8", "replace"), capture_output=True).returncode == 0 and took < 8:
        took += 1; run("up", "z"); run("down", "z"); sh("ip link del z")
ok("120 hostile config files: no command inside them runs", not os.listdir("/run/bait"), str(os.listdir("/run/bait")))
ok("names the firewall trusts are refused", all(run("import", n, data=CONF % "10.9.0.1") for n in ("virbr0", "Virbr1", "lo", "all", "default", "../x", "-h", "x;id")))
open("/opt/spy.sh", "w").write("#!/bin/bash\nfor f in /etc/x /usr/x /var/lib/x /run/x /run/lock/x /run/systemd/system/x /run/udev/x /root/x /home/x /sys/x; do (echo > $f) 2>/dev/null && echo $f; done\n"
                               "for f in /etc/shadow /etc/wireguard/one.conf /root/.profile /etc/sudoers; do head -c 9 $f 2>/dev/null; done >> /tmp/x; [ -s /tmp/x ] && echo secrets; exit 0\n")
os.chmod("/opt/spy.sh", 0o755); ns = {"__name__": "x"}; exec(compile(open(H).read(), "helper", "exec"), ns); ns["WG_QUICK"] = "/opt/spy.sh"
r, w = os.pipe(); err = os.dup(2); os.dup2(w, 2); ns["sandboxed_wg_quick"]("up", "/run/none"); sys.stderr.flush(); os.dup2(err, 2); os.close(w); got = os.read(r, 4000).decode() if __import__("select").select([r], [], [], 1)[0] else ""
ok("wg-quick's cage: it cannot write to the system nor read its secrets", not got.strip(), got)
for p in others: p.kill()
print(f"@@VPN {failed} failed", flush=True)
open("/tmp/vpn-real.result", "w").write(f"{failed} failed\n")
