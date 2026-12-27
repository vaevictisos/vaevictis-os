# Can you read shell or Python? We need your eyes

VaeVictis OS is Debian 13 with a small layer of our own on top. That layer was written with AI assistants (Gemini for
the first versions of the desktop apps, Claude for the rest) by a one-person hobby project. The maintainer is not a programmer.

So far it has had AI-assisted reviews only (not an independent security audit) and automatic checks.
**No person has ever reviewed it.** That is what we are asking for.

You do not need to read everything. Pick one file. These are the programs that run as root on an installed system,
from the shortest to the longest:

| File | Size | What it does | How it gets root |
|---|---|---|---|
| `build/vv-panic-action` | sh, 36 lines | Cuts the network and powers off | sudoers rule, no password |
| `build/vv-grub-password` | bash, 165 lines | Sets the boot menu password | `sudo` |
| `build/vv-nvidia` | bash, 285 lines | Installs or removes the NVIDIA driver from Debian | `sudo` |
| `build/v-snap` | bash, 436 lines | Snapshots with rsync, restore of the system | `sudo` |
| `build/vv-vpn-helper` | Python, 817 lines | WireGuard backend and kill switch | `pkexec` (polkit) |
| `build/vaevictis_install.sh` | bash, 1017 lines | The installer, with optional LUKS encryption | root in the live session |

What we would like to know is simple: **can this program be made to do something it should not?**

Useful to have at hand: [THREAT-MODEL.md](THREAT-MODEL.md) (what the system defends against and what it does not)
and `tests/` (the tests that exist). In 1.4.1 attacking these programs for real, instead of reading them, found holes that the
reviews had missed: see the [changelog](CHANGELOG.md). There may be others.

## How to tell us

- A problem that could be used against users: privately, with the "Report a vulnerability" button on the Security tab.
- Anything else: a Discussion or an issue.
- "I read this file and found nothing" is useful too. Please say which file.

Thank you for your time.
