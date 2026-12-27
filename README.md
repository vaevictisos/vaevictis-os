# VaeVictis OS

A hardened **Debian 13 (trixie)** desktop for people who want to switch to Linux and protect their data better.
Live USB, graphical desktop (GNOME), an installer with disk encryption (on by default). Free, open, and meant to be honest about what it does and does not do.

**Status: 1.4.1, the current version.** Debian keeps the system updated; our own tools get fixes when needed, best effort (see below). Download page: <https://vaevictisos.org/>

**Installed 1.1 to 1.4?** The fixes of 1.4.1 come as two packages in the
[1.4.1 release](https://github.com/vaevictisos/vaevictis-os/releases/tag/v1.4.1): how to check and install them, and what else each
older version needs, is in [docs/UPDATING.md](docs/UPDATING.md).

> **Before you download: what VaeVictis is, and what it is not**
>
> - **Debian underneath.** The kernel, the packages and the security updates come from Debian 13 and its security team.
> - **A small layer of our own.** The installer, the VPN manager, the panic button, v-snap, vv-icone, Aurora and LinPaint+ are open source, written with AI assistants by a one-person hobby project, and reviewed with AI tools (Lumo 2.0 Max by Proton, Argon by Google and Claude Opus 5.5 Extra by Anthropic). That is not an independent security audit.
> - **As is, no warranty.** Free under GPL-3.0, without warranty of any kind. Not designed for high-risk use, such as people targeted by well-funded attackers. Keep backups: you use it at your own risk.
>
> Every protection described here is designed to reduce a risk; none is guaranteed (GPL-3.0, sections 15 and 16). Read the
> [threat model](THREAT-MODEL.md) and keep backups. Full text, also in Italian: [DISCLAIMER.md](DISCLAIMER.md).

> **Installed 1.0? Run the four commands of the [2026-10-12 security notice](docs/SECURITY-NOTICE-2026-10-12.md)**
> (one minute, then log out and back in). Installs from the 1.0.1 or 1.1 ISO are not affected.
>
> **Coming from 1.0 or 1.0.1:** what of the newer releases you can apply yourself (removing the HIDS, two kernel
> settings) and what needs a new installation: [docs/FROM-1.0.md](docs/FROM-1.0.md).

## Best effort, no deadlines

Debian's security updates keep arriving through `apt` as usual. VaeVictis's own tools get fixes when needed, on a best-effort basis, with no guaranteed response time. The project may stop at any time; if that happens, a notice will say so. Installed systems keep receiving Debian's updates, which do not depend on this project.

## Download and verify

Get the ISO, `SHA256SUMS`, `SHA256SUMS.asc` and `vaevictis-release-key.asc` from the release, then:

```bash
sha256sum -c SHA256SUMS                          # must print: OK
gpg --show-keys vaevictis-release-key.asc        # the fingerprint must be 0A41158C1DD6718D3D3FFED068486B39B2A99993
gpg --import vaevictis-release-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS           # must say: Good signature from "VaeVictis OS Archive Signing Key"
```

The release key (it also signed the APT repository, now closed): `0A41 158C 1DD6 718D 3D3F  FED0 6848 6B39 B2A9 9993`. Compare
the fingerprint with the one on <https://vaevictisos.org>: two places that would both have to be changed by an attacker. (Releases before 1.1 have only the `.sha256` file.)

Put it on a USB stick (4 GB or more, it will be erased). On Linux the repository has a guarded tool, `build/vv-usb`, that
refuses system disks and shows you what it is about to erase; `dd` and balenaEtcher work too.

Requirements: 64-bit PC (BIOS or UEFI), 4 GB RAM or more, 20 GB disk to install.
**Secure Boot is not supported yet** (the boot loader is not signed): switch it off in the firmware settings.

## The live session

You are logged in automatically as **`user`**, password **`live`**, with passwordless `sudo`. The password is public on purpose and
valid only in the live session. Nothing is saved to the USB stick. The installed system has **no autologin and no preset password**.

## What is inside

- **A small, original installer** (`vaevictis_install.sh`, plain shell, no heavy framework): it copies the live system to the disk with
  rsync. You choose the disk and design the layout yourself: size of `/`, optional separate `/home`, and any **extra mount points**
  (`/srv`, `/data`, `/var/log`...; `/var` itself has to stay on `/`) each with the filesystem you want: **ext4, xfs or btrfs**
  (default ext4: light and fast).
  It shows the free space before every size question and checks each size against it (the root partition must hold the system).
  It takes a **whole disk and erases it** (it cannot install next to another system), switches the live session to your keyboard layout and checks it with a short typing test, tells an
  SSD to drop its old data (TRIM) before writing, and mounts the EFI partition and `/boot` (a partition of its own only with encryption)
  `nosuid,nodev,noexec`, `/home` and data partitions `nosuid,nodev`.
- **Disk encryption (cryptsetup, LUKS2)**, on by default, you can decline it: the root, `/home` and extra partitions, swap with
  a new random key at every start, one passphrase typed at boot (8 characters or more: letters without accents, digits, spaces). `/boot` stays unencrypted so GRUB can start: see the [threat model](THREAT-MODEL.md).
- **Boot menu password (GRUB), always set by the installer:** VaeVictis starts normally without it; it is asked only to change the
  start options or open the GRUB console, which could otherwise skip your login. Username `grub`; change it with
  `sudo vv-grub-password`. It must differ from your other passwords (its hash is on the unencrypted `/boot`).
- **Boot screens:** a minimal GRUB menu with a large countdown, and a Plymouth screen (logo, progress bar, the passphrase box
  with the keyboard in use), at the monitor's own resolution (the installer reads it). `Esc` shows every boot message, as before.
- **Firewall (nftables):** incoming traffic dropped (SSH only while it runs), forwarding dropped except for virtual machines
  (libvirt), outgoing traffic **not blocked**. `sudo nft list ruleset` shows exactly what is active.
- **Nothing listens by default.** SSH is installed and hardened (port 2299, ed25519 keys only, no root, only the `sshusers`
  group, no sftp, post-quantum key exchange first, fail2ban) but switched off. The firewall opens its port only while it runs,
  with at most 4 new connections a minute from one address.
- **Hardened kernel settings** (`vv-secure`): strict reverse-path filter on the VPN tunnel, the virtual networks and any
  connection without a default route (a packet is dropped if replies to its sender would leave through another
  interface); NetworkManager keeps the connection to the internet in loose mode on purpose, so that two connections at
  once keep working; hidden kernel pointers, restricted `dmesg`/BPF/ptrace, no core dumps, protected
  links and FIFOs, no typing into other terminals (TIOCSTI), `io_uring` off. Hardened boot options (memory wiped on allocation and free, `slab_nomerge`, IPv6 off...) are on in the live
  session and offered by the installer (default: yes). A "compatibility" live boot entry switches the extra hardening off if your
  hardware has trouble.
- **AppArmor**, CPU microcode, **automatic security updates** from Debian (`unattended-upgrades`, on by default).
- **The programs that open files from anywhere run in a sandbox** (`vv-sandbox`, bubblewrap, the isolation Flatpak uses): Aurora
  and LinPaint+ have **no network of their own**, see the system read-only, and reach D-Bus only through a filter. The hidden files
  and folders of your home (SSH and GPG keys, keyrings, password stores, browser profiles, settings and caches of other programs) are
  covered; only fonts, icons, graphics caches and the names of the data folders are shown again. They **can read** the normal
  files and folders of your home and **can change** those in your data folders (Documents, Pictures, Music...) and in the folder of
  the file you open. A malicious song or image that exploited a bug in FFmpeg, Qt, Pillow or Tk is meant to stay shut in there (a bug
  in the kernel or in bubblewrap itself could still let it out). The limits are in the [threat model](THREAT-MODEL.md).
- **VPN manager** (`vv-vpn`): WireGuard front-end with a kill switch and IPv6-aware configs. Works with any plain WireGuard
  client `.conf` with one server, as providers give them (tested with ProtonVPN files); configs with commands (`PostUp`...)
  are refused, and so is a config that sends all traffic through the tunnel without a DNS server reached through it. Privileged steps ask for your
  password; WireGuard itself runs in a systemd sandbox that can only configure the network. The **kill switch** is off until you
  tick it. With it on, and a config that sends all traffic through the tunnel, the firewall is set to block what the PC and the
  virtual machines on libvirt's networks send outside the tunnel, also while it reconnects or if reconnecting fails. It does not
  survive a restart: it is on again when you connect again.
- **Tools:** KeePassXC (offline password manager), mat2 (metadata cleaner), Panic Mode (cut the network and power off), Lynis,
  uBlock Origin preinstalled in Firefox ESR, an optional NVIDIA proprietary driver installer (`vv-nvidia`, with a launcher on the desktop).
- **Virtual machines, built in:** QEMU/KVM, libvirt, `virt-manager`, and `virt-install` are preinstalled, so you can
  try other systems without installing anything. As a guest, the QEMU guest agent and the SPICE agent are included (clipboard sharing,
  window resizing).
- **A familiar desktop:** GNOME 48 with the **Dash to Dock** extension (a dock to start and switch apps), **Blur my Shell**
  (the wallpaper behind the overview) and the standard GNOME extensions, GNOME's dark style, the **VaeVictis-Dark** icons
  (folders and apps drawn for VaeVictis, on top of Papirus-Dark), **Ptyxis** as the terminal, **Showtime** for videos, plus the usual GNOME apps
  (Files, Calendar, Maps, Weather, Disks, Text Editor and others).
- **The whole software list, from the image itself:** every release carries `PACKAGES.txt`, the name and version of each package in
  the ISO (1507 for 1.0), so you can read exactly what is installed before you boot it.
- **Simple desktop apps for people coming from Windows or macOS**, so you do not need to learn heavyweight tools on day one: **Aurora** (music player) and **LinPaint+** (a Paint-style editor that also takes screenshots you can edit right away), next to LibreOffice for documents and Debian's PDF viewer. Aurora and LinPaint+ run in their sandbox, without network. (VaeVictis PDF, in 1.0 and 1.1, was removed in 1.2.)
- **Snapshots without Timeshift** (`v-snap`): a small menu-driven tool using rsync and hard links. It takes a snapshot of the whole
  system (with the kernels in `/boot`, without `/home`) or backs up any folder, keeps the snapshots on the system disk or on an
  **encrypted** external disk (snapshots hold the system's secrets), and only changed files use new space. List, restore (it puts
  back the matching kernels and updates GRUB) and delete from the same menu. Run it with `sudo v-snap`.
- The **Welcome window** shows these settings read live from the running system, so you do not have to trust this page.

## Updating

Everything updates from Debian with `apt`; security updates are installed automatically. You do not need a new ISO for that.
VaeVictis has **no APT repository of its own any more**: it was closed with 1.2 (why: [docs/APT-REPOSITORY.md](docs/APT-REPOSITORY.md)).
Systems installed from 1.1: install the last fixes and remove the repository as described in [docs/UPDATING.md](docs/UPDATING.md).
From 1.0 or 1.0.1: [docs/FROM-1.0.md](docs/FROM-1.0.md).

## What it does NOT do

- It is **not an anonymity system**: no Tor, your provider sees your traffic unless you use a VPN you trust.
- **No Secure Boot** support yet; **`/boot` is not encrypted**, so someone who can start the computer from another disk can tamper
  with it (the GRUB password stops changes at the boot menu, not that). A firmware password and no booting from USB make it harder.
- Panic Mode is **not a secure erase**: it cuts the network and powers off; RAM is not wiped.
- The sandbox covers Aurora and LinPaint+ only: Firefox has its own; the PDF viewer, LibreOffice and other programs have none of ours.
  Inside it, a malicious file can still read the normal files of your home and change those in your data folders.
- No persistence in the live session. The proprietary NVIDIA driver is not included (optional script).

## Network activity

No telemetry, no analytics. By default the system connects by itself only to Debian's servers (updates and package lists, with
`apt` and GNOME Software, which also loads pictures of the apps) and to the time servers of Debian's pool (the clock). The programs
you start connect to what they need. We check this by recording the traffic of a virtual machine (`VV_PCAP`, in
[docs/BUILDING.md](docs/BUILDING.md)).

- **GNOME Software: star ratings and reviews are off** (since 1.4.1). With them on, it downloads the ratings from
  `odrs.gnome.org` by itself, and asks for the reviews of an app with a code that stays the same for your user on that PC. You want
  them back? `gsettings set org.gnome.software review-server 'https://odrs.gnome.org/1.0/reviews/api'`
- **Location is off.** GNOME's location service still looks up the name of its server (`api.beacondb.net`) in your DNS when the
  desktop starts. It connects to it only if you switch Location on in Settings and an app, or GNOME itself, asks where you are.
- **The Welcome window** asks `github.com` for the number of the latest VaeVictis version only when you press **Check for updates**. The
  monthly reminder only counts the days on your computer. To switch it off: tick "Do not remind me again", or
  `echo never > ~/.config/vaevictis/update-reminder`.
- **The VPN manager** asks `ifconfig.me` for your public IP only when you press its button.

Firefox ESR has system policies (`/etc/firefox/policies/policies.json`): no telemetry, no studies,
strict tracking protection (you can switch it back to Standard in its settings if a site breaks), no sponsored content. Verify with `sudo nft list ruleset` and `ss -tulpn`.

## Build it yourself

Everything that makes the ISO is in `build/`, in plain shell and Python, readable top to bottom. See [docs/BUILDING.md](docs/BUILDING.md).
`vv-verify-iso` checks a finished image before you publish it, and `vv-release` refuses to produce a release if anything personal
(keys, history, users, VPN configs) is still inside.

## Repository layout

| Path | What |
|---|---|
| `build/` | the `vv-*` tools, installer, programs, boot screens, desktop files: all that goes into the image (keep the files together: scripts find each other next to themselves) |
| `packaging/` | the Debian packages (`vaevictis-aurora`, `vaevictis-tools`; for installed systems `vaevictis-hardening` (from 1.1 to 1.4) and `vaevictis-desktop` (from 1.1 or 1.2); and the last `vaevictis-archive-keyring`, which removes the closed repository) |
| `tests/` | tests that run on any Linux machine (VPN helper, kill switch, sandbox) |
| `docs/` | build guide, updating, coming from 1.0, the closed APT repository |
| `DISCLAIMER.md` | no warranty, limitation of liability, not for critical use (English and Italian) |
| `THREAT-MODEL.md` | what it is meant to protect against, and what it does not |
| `SECURITY.md` | how to report a vulnerability |
| `CHANGELOG.md` | release notes |

## How it is made

VaeVictis is a one-person project. The maintainer is not a professional programmer: the code was written entirely by AI assistants, under his direction: the first versions of the desktop apps (Aurora, LinPaint+) were generated with **Gemini (Google)**; the installer, the `vv-*` tools, the optimisation and the hardening of the apps were done with **Claude (Anthropic)**. Releases are tested before publication (including a complete LUKS install in a virtual machine), and the build is scripted and public; testing finds some bugs, not all. Nobody has independently audited the code yet. If you can read shell or Python, a review is very welcome (see [SECURITY.md](SECURITY.md) to report problems privately).

## Warranty and licence

Provided **as is, without warranty of any kind**, express or implied, as the GPL-3.0 states (sections 15 and 16): the author is not
liable for damage, data loss or any security incident arising from its use. No protection described in this repository or on the
project's websites is guaranteed: see [DISCLAIMER.md](DISCLAIMER.md). Try it in a virtual machine or from the USB stick first. **The installer erases
the whole disk you select: back up your data first.**

The VaeVictis scripts and programs in this repository are released under the **GNU General Public License v3.0 or later** (see `LICENSE`).
The system is made of Debian packages, each under its own licence (see `/usr/share/doc/*/copyright` inside the ISO).
Artwork (logo, wallpaper) is not covered by the GPL unless stated: please ask before reusing it.

## Free, and staying free

No paid version, no paid support. Donations, if you want to give any, are voluntary and buy no support, features or priority.
