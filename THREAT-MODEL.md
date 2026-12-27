# Threat model

VaeVictis OS is a **hardened everyday desktop**, not an anonymity or anti-forensics system. This page says what it is meant to
protect against, what it is not, and which parts you have to trust.

**Nothing here is a guarantee.** Each measure is designed to reduce a risk; a bug in VaeVictis, in Debian, in the kernel or in
the hardware can defeat any of them. VaeVictis is provided as is, without warranty (GPL-3.0, sections 15 and 16): see [DISCLAIMER.md](DISCLAIMER.md).

## Who it is for

A person leaving Windows or macOS who wants a desktop with protective defaults: no open ports, disk encryption (you can decline it in
the installer), automatic security updates, no telemetry, and a few honest tools (VPN, password manager, snapshots).

## What it is meant to protect against

| Threat | How |
|---|---|
| Remote attackers scanning the internet | Nothing listens by default; incoming traffic is dropped; SSH off (if you turn it on: ed25519 keys only, its port opened by the firewall only while it runs, rate limited, fail2ban) |
| Your laptop is lost or stolen while powered off | LUKS2 on root and `/home`, encrypted swap, if you chose encryption in the installer |
| A malicious song or image | Aurora and LinPaint+ run in a sandbox: no network of its own, the system read-only, the hidden files and folders of the home covered (keys, keyrings, browser profiles, settings and caches of other programs), D-Bus filtered. They can read the normal files of the home and change those in the data folders. PDFs open in Debian's viewer, outside this sandbox |
| Someone at the keyboard changing the start options to skip the login | GRUB password: starting needs none, editing the entries or the GRUB console does |
| Memory-corruption exploitation | `init_on_alloc`/`init_on_free`, `slab_nomerge`, `randomize_kstack_offset`, `vsyscall=none`, restricted `dmesg`, BPF, ptrace, kernel pointers. The first four are boot options: on in the live session, on in the installed system unless you declined them in the installer |
| Network snooping on public Wi-Fi | WireGuard VPN manager; its kill switch, when you switch it on, is designed to block what goes outside the tunnel, also during a reconnect and for the virtual machines on libvirt's networks (limits below). You must trust the VPN provider: import configuration files only from a provider you trust. VaeVictis rejects scripts inside them, but cannot vouch for the provider |
| A bug in the VPN tools turned against the system | Configs read with a whitelist (no commands); every value is written again in its standard form and checked a second time before WireGuard reads it; one server per config, and a config that sends all traffic through the tunnel must name a DNS server that is reached through it; WireGuard runs in a systemd sandbox with only `CAP_NET_ADMIN` and a read-only system |
| Known bugs in installed software | Automatic security updates from Debian. VaeVictis has no package repository of its own since 1.2 ([why](docs/APT-REPOSITORY.md)): fixes of its own tools come as files of a GitHub release |
| Metadata leaks in documents you share | mat2 |

## What it does NOT protect against

- **Targeted or state-level attackers.** No claim is made against them.
- **Anonymity.** No Tor, no traffic shaping. Your VPN provider (or ISP) sees your traffic.
- **Physical access to a running or sleeping machine** (cold-boot memory attacks, DMA).
- **Tampering with `/boot` while the machine is off.** `/boot` is unencrypted so GRUB can start, and Secure Boot is not
  supported, so an "evil maid" who can start the computer from another disk can replace the kernel or initramfs, or the GRUB
  configuration with its password. The GRUB password stops changes made at the boot menu only. A firmware (BIOS/UEFI) password
  and no booting from USB make the attack much harder.
- **A malicious or compromised root**, or malware running as your user that waits for you to type your password.
- **Programs outside the sandbox** (LibreOffice, the PDF viewer, and anything you install yourself) opening malicious files.
- **Everything inside the sandbox.** A malicious file opened there can still read the normal files and folders of your home and
  change those in your data folders. A new hidden folder created directly in the home while the program runs is visible to it until
  it is closed. A hidden link to a place outside the home is covered only if its name is one of the known ones. Until 1.4 the sandbox
  covered a list of known names, and new places such as `~/.config/mozilla` (Firefox 147 and later) were not on it; and when a data folder had been deleted, the whole home became
  writable. Both fixed in 1.4.1. The sandbox does not filter system calls: a bug in the kernel could let a program out of it.
- **A VPN without its kill switch.** It is off until you switch it on, and off after a restart until you connect again. It works
  only with a config that sends all traffic through the tunnel. The connection to the VPN server itself and DHCP, which the network
  needs, are let through. A virtual machine attached directly to the network card (macvtap)
  does not pass through the PC's firewall: the kill switch does not cover it. Its rules live in the kernel's firewall: a program
  or a command that deletes all the rules (`nft flush ruleset`) deletes them too, and the window does not notice. Until 1.4 every
  update of the package `nftables` did that.
- **Malicious firmware**, hardware implants, or a compromised Debian archive.
- **Browser fingerprinting and web tracking** beyond uBlock Origin and Firefox's strict tracking protection.

## Removed in 1.1: the HIDS

1.0 and 1.0.1 shipped a file-integrity monitor (HIDS) running as root. It was removed in 1.1: it was the largest piece of this
project's own code always running with full privileges, and a tripwire that a root attacker can switch off adds little against the
threats above. The sandbox, the GRUB password and the least-privilege VPN replace it with protections that do not depend on noticing
an intrusion after the fact.

## Things you must trust

- Debian and its archive signatures.
- The VaeVictis scripts in this repository (small, readable, GPL) and the way the ISO was built: verify your download with the
  published SHA-256 and GPG signature, and compare the package list (`PACKAGES.txt`, SBOM) published with each release.
- Your VPN provider, if you use one.
- Nothing of a VaeVictis APT repository: it was closed with 1.2 ([docs/APT-REPOSITORY.md](docs/APT-REPOSITORY.md)). Systems
  installed from 1.1 trust it until they remove it ([docs/UPDATING.md](docs/UPDATING.md)).

## Defaults that are public on purpose

- Live session: user `user`, password `live`, passwordless `sudo`. Valid only in the live session; the installed system has none of it (since 1.0.1: systems installed from 1.0 need the
  [2026-10-12 security notice](docs/SECURITY-NOTICE-2026-10-12.md)).
- The firewall allows all outgoing traffic. This is deliberate: blocking outgoing ports by default breaks normal use and gives
  a false sense of safety. If you need an egress policy, edit `/etc/nftables.conf`.

## Reporting a problem

See [SECURITY.md](SECURITY.md).
