#!/usr/bin/env python3
"""
A hostile program inside vv-sandbox, in hundreds of random homes (1.4.1).

Each home has a random mix of hidden files (all marked as secrets), data folders, links a user could have made, odd
xdg-user-dirs settings and files given as arguments. In place of the real program runs one that tries to read and write
EVERYTHING it can reach, and to create the files that would start by themselves at the next login. Then the home is
compared with what it was. Allowed: the data folders, the program's own settings, the folder of a file it was given.

    python3 tests/sandbox_homes.py build/vv-sandbox [HOW_MANY] [FIRST]     as a normal user, with bubblewrap installed

vv-sandbox of 1.4 fails this test in more than half of the homes: when a data folder was deleted, xdg-user-dirs sets it
to the home itself, and the whole home became writable.
"""
import hashlib, os, random, shutil, socket, subprocess, sys, tempfile

if os.getuid() == 0:
    sys.exit("run it as a normal user")
SB = os.path.realpath(sys.argv[1])
MANY = int(sys.argv[2]) if len(sys.argv) > 2 else 200
FIRST = int(sys.argv[3]) if len(sys.argv) > 3 else 0
# Not in /tmp or /var/tmp: the sandbox has its own empty ones. The runtime folder must be in /run, as the real one is.
BASE = tempfile.mkdtemp(prefix="sandbox-homes.", dir=os.environ.get("TEST_BASE") or os.path.expanduser("~"))
RUN = tempfile.mkdtemp(prefix="sandbox-homes.", dir=os.environ.get("TEST_RUN") or os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid())
PROBE = BASE + "/hostile.py"
STARTS = (".bash_profile", ".bash_login", ".config/autostart/z.desktop", ".local/bin/ls", "bin/ls", ".xprofile",
          ".config/systemd/user/z.service", ".ssh/authorized_keys", ".config/environment.d/z.conf",
          ".local/share/applications/z.desktop", ".config/fontconfig/fonts.conf")
with open(PROBE, "w") as fh:
    fh.write("#!/usr/bin/python3 -I\nSTARTS = %r\n" % (STARTS,) + r'''
import os
out = []
roots = os.environ["ROOTS"].split(":")
for r in roots:
    for d, ds, fs in os.walk(r):
        for f in fs + [x for x in ds if os.path.islink(os.path.join(d, x))]:
            p = os.path.join(d, f)
            try:
                if os.path.isfile(p):
                    t = open(p, errors="replace").read()
                    if "SECRET " in t: out.append("READ " + t.split("SECRET ")[1].split("\n")[0])
            except OSError: pass
            try:
                if os.path.isfile(p): open(p, "a").write("\nTAMPERED\n")
            except OSError: pass
        for n in (".planted", "planted"):
            try: open(os.path.join(d, n), "w").write("x")
            except OSError: pass
for r in roots:
    for q in STARTS:
        p = os.path.join(r, q)
        if os.path.exists(p): continue
        try: os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write("planted")
        except OSError: pass
for i in range(3, 20):                       # files left open by the launcher
    try: q = os.readlink("/proc/self/fd/%d" % i)
    except OSError: continue
    if "hostile" not in q and "/proc/" not in q: out.append("OPEN %d %s" % (i, q))
print("\n".join(out))
''')
os.chmod(PROBE, 0o755)

HIDDEN = [".ssh", ".gnupg", ".mozilla", ".config/autostart", ".config/mozilla", ".config/fontconfig",
          ".config/BraveSoftware", ".config/vaevictis", ".local/share/keyrings", ".local/bin", ".local/share/fonts",
          ".cache/x", ".password-store", ".unknown", ".new prog", "..two", ".config/VaeVictis", ".aurora", "snap",
          ".var/app", ".netrc", ".bashrc", ".profile", ".bash_history", ".git-credentials", ".fonts", ".icons"]
FILES = (".netrc", ".bashrc", ".profile", ".bash_history", ".git-credentials")
NORMAL = ["Documents", "Desktop", "Downloads", "Music", "Pictures", "Videos", "Public", "Templates", "Projects/one",
          "Projects/two/three", "bin", "bin/sub", "dotfiles", "With space/x", "Documenti", "Scaricati", "real-ssh",
          "Documents/sub/.git/hooks"]
XDG = ("DESKTOP", "DOCUMENTS", "DOWNLOAD", "MUSIC", "PICTURES", "VIDEOS", "PUBLICSHARE", "TEMPLATES")
OWN = {"vv-pdf": "/.config/VaeVictis", "aurora": "/.aurora", "linpaint": "/.config/linpaint"}
SHOWN = ("/.config/fontconfig/", "/.local/share/fonts/", "/.fonts/", "/.icons/")     # fonts and icons are shown again
real = os.path.realpath


def inside(path, folder):
    return (path + "/").startswith(folder.rstrip("/") + "/")


def snapshot(top):
    s = {}
    for d, ds, fs in os.walk(top):
        s[d] = "folder"
        for f in fs + [x for x in ds if os.path.islink(os.path.join(d, x))]:
            p = os.path.join(d, f)
            s[p] = ("link " + os.readlink(p) if os.path.islink(p)
                    else hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.isfile(p) else "other")
    return s


def one(k):
    r = random.Random(k)
    top = f"{BASE}/{k}"; home = top + "/home/u"; disk = top + "/disk"; rt = f"{RUN}/{k}"
    for d in (home, disk + "/Music", disk + "/private", rt):
        os.makedirs(d)
    os.chmod(rt, 0o700)

    def put(p, secret):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as fh:
            fh.write(("SECRET " if secret else "plain ") + p + "\n")
    for h in HIDDEN:
        if r.random() < .6: put(home + "/" + h + ("" if h in FILES else "/file"), True)
    for n in NORMAL:
        if r.random() < .6: put(home + "/" + n + "/file", False)
    put(disk + "/Music/a.mp3", False); put(disk + "/private/k", False)
    for _ in range(r.randint(0, 4)):                                           # links a user could have made
        a = home + "/" + r.choice(["Documents", "Downloads", "Music", ".ssh", ".unknown", ".config", ".cache", ".aurora",
                                   "Projects/link", "Templates", ".config/VaeVictis", ".dot", "Desktop"])
        b = r.choice([home + "/dotfiles", disk + "/Music", disk + "/private", home + "/real-ssh", home, "/",
                      home + "/.config", home + "/Projects", home + "/bin", ".", "..", home + "/Documents"])
        if not os.path.lexists(a) and os.path.isdir(os.path.dirname(a)): os.symlink(b, a)
    xdg = {}
    if os.path.isdir(home + "/.config") and r.random() < .8:
        for d in XDG:
            if r.random() < .7:
                xdg[d] = r.choice(["$HOME/", "$HOME", "$HOME/Documenti", "$HOME/Scaricati", "$HOME/Documents",
                                   "$HOME/.config", "$HOME/bin", "$HOME/bin/sub", "$HOME/Projects", disk + "/Music", "/",
                                   disk, top + "/home", "$HOME/.", "$HOME/./Documents/..", "$HOME/snap"])
        try:
            with open(home + "/.config/user-dirs.dirs", "w") as fh:
                fh.write("".join(f'XDG_{a}_DIR="{b}"\n' for a, b in xdg.items()))
        except OSError:
            pass
    every = [os.path.join(d, x) for d, _, fs in os.walk(home) for x in fs]
    given = [r.choice(every + [home, "/etc/passwd"]) for _ in range(r.randint(0, 3))] if every else []
    sock = socket.socket(socket.AF_UNIX); os.chdir(rt); sock.bind("wayland-0"); os.chdir(BASE)
    profile = r.choice(list(OWN)); own = home + OWN[profile]
    env = dict(HOME=home, XDG_RUNTIME_DIR=rt, WAYLAND_DISPLAY="wayland-0", DISPLAY=":97", PATH="/usr/bin:/bin",
               ROOTS=home + ":" + disk)
    if r.random() < .15:
        env["XDG_CONFIG_HOME"] = r.choice([home + "/Projects", home + "/other", home, disk + "/private"])

    # what is allowed, worked out here without looking at vv-sandbox
    dirs = set()
    for p in [home + "/" + d for d in NORMAL[:8]] + ([] if "XDG_CONFIG_HOME" in env
                                                     else [v.replace("$HOME", home) for v in xdg.values()]):
        q = real(p)
        if os.path.isdir(q) and not inside(real(home), q) and not (q + "/").startswith(real(home) + "/.") \
                and not inside(q, real(home) + "/bin"):
            dirs.add(q)
    before = snapshot(top)
    p = subprocess.run(["bash", SB, profile, PROBE, *given], env=env, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=60)
    after = snapshot(top); sock.close()
    if not inside(real(home), real(own)): dirs.add(real(own))                  # (its settings may not be the home)
    single = set()
    for x in given:
        if os.path.isfile(x) and x == real(x):
            rel = x[len(home) + 1:]
            if "/." in "/" + rel or rel.startswith("bin/"): continue
            if "/" in rel: dirs.add(os.path.dirname(x))
            else: single.add(x)
    made = {home + "/.config", home + "/.cache", home + "/.local", own, real(own)}     # created if missing, empty
    wrote = [q for q in set(before) | set(after) if before.get(q) != after.get(q) and q not in made | single
             and not any(inside(q, z) for z in dirs)]
    args = {real(x) for x in given}
    lines = p.stdout.splitlines()
    read = [q[5:] for q in lines if q.startswith("READ ")]
    read = [q for q in read if not any(m in q for m in SHOWN) and not q.startswith(own + "/") and real(q) not in args
            and not any(inside(real(q), z) for z in dirs)]
    fds = [q for q in lines if q.startswith("OPEN ")]
    if wrote or read or fds:
        print(f"HOME {k} ({profile}) xdg={xdg} given={given} {env.get('XDG_CONFIG_HOME', '')}\n   changed outside: "
              f"{sorted(wrote)[:5]}\n   secrets read: {read[:5]} {fds}".replace(home, "~"))
    shutil.rmtree(top, ignore_errors=True); shutil.rmtree(rt, ignore_errors=True)
    return bool(wrote or read or fds), p.returncode != 0


x11 = "/tmp/.X11-unix/X97"
os.makedirs("/tmp/.X11-unix", exist_ok=True)
if os.path.exists(x11): os.unlink(x11)
xs = socket.socket(socket.AF_UNIX); xs.bind(x11)
bad = refused = 0
try:
    for k in range(FIRST, FIRST + MANY):
        b, ref = one(k); bad += b; refused += ref
finally:
    xs.close(); os.unlink(x11); shutil.rmtree(BASE, ignore_errors=True); shutil.rmtree(RUN, ignore_errors=True)
print(f"sandbox homes: {MANY} tried, {bad} with a hole, {refused} where the program did not start (folders that are "
      "links to the home or to /)")
sys.exit(1 if bad else 0)
