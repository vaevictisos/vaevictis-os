# Updating VaeVictis

## Everything updates from Debian

The system is set to install Debian's security fixes by itself every day (`unattended-upgrades`), and `sudo apt update && sudo apt full-upgrade`
brings the rest up to date. You do **not** need a new ISO for this: the ISO is only the way to install the system the first time.

VaeVictis has **no APT repository of its own** any more: it was closed with 1.2 ([why](APT-REPOSITORY.md)). A fix of
VaeVictis's own tools, when one is needed, is published as a file in a release.

**How do I know that there is a new version?** From 1.4.1 on, open **VaeVictis Welcome** (in the menu; if you
installed from 1.3.1 or earlier, `vv-welcome --force` in a terminal) and press **Check for updates**: it asks github.com for the
number of the latest version, only when you press it, and installs nothing. Once a month, at login, a small window
reminds an administrator of it, without connecting to anything. Before 1.4.1: look at the
[releases page](https://github.com/vaevictisos/vaevictis-os/releases).

## Installed from 1.1, 1.2, 1.3, 1.3.1 or 1.4: what 1.4.1 brings

The [1.4.1 release](https://github.com/vaevictisos/vaevictis-os/releases/tag/v1.4.1) has two packages; they also contain what the
two packages of 1.4 had. Download them with `SHA256SUMS`, `SHA256SUMS.asc` and `vaevictis-release-key.asc` into one folder, then in
that folder:

```bash
gpg --show-keys vaevictis-release-key.asc        # the fingerprint must be 0A41158C1DD6718D3D3FFED068486B39B2A99993
gpg --import vaevictis-release-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS           # must say: Good signature
sha256sum --ignore-missing -c SHA256SUMS         # each package: OK
sudo apt install ./vaevictis-tools_1.6.1_all.deb ./vaevictis-hardening_1.4.1_all.deb
```

Close Aurora and LinPaint+ first, and log out and back in afterwards. Read what the packages print: each one says what it changed
and what it left alone. A file is replaced only if it is exactly a version VaeVictis shipped.

**Do it also if everything seems to work.** On a system where one of the folders Desktop, Documents, Downloads, Music, Pictures,
Videos, Public or Templates was deleted, the sandbox of 1.4 and earlier lets a malicious song or image write in the whole home. To
see if yours is one of them: `grep 'HOME/"' ~/.config/user-dirs.dirs` prints a line for each deleted folder. And the VPN kill switch can
disappear when Debian updates `nftables`. The [changelog](../CHANGELOG.md) has the details.

- **`vaevictis-tools` 1.6.1** brings the new sandbox of Aurora and LinPaint+ (it never opens the whole home, and it covers the hidden files
  and folders whatever their name; before, a list of names, on which the new place of the Firefox profile was missing), the fixes of the VPN
  program, of the Panic button, of `v-snap` and of the NVIDIA driver helper, and the Welcome window, with the button that looks for a new
  version and its monthly reminder. If you do not have `vaevictis-tools` 1.5.0 or later yet, it also
  brings the VPN fix of 1.3.1: switch the VPN off before you install it, and read point 1 of the next section.
- **`vaevictis-hardening` 1.4.1** keeps the VPN kill switch and the fail2ban bans in place when the firewall is restarted (you need both
  packages for the fixes of the VPN), and switches off the star ratings and reviews of GNOME Software. To check it, after the new login:
  `gsettings get org.gnome.software review-server` shows `''`. To have them back:
  `gsettings set org.gnome.software review-server 'https://odrs.gnome.org/1.0/reviews/api'`. On a system installed from 1.3.1 or
  earlier it also stops the audio server (PipeWire) from loading modules when a program asks for it; on one installed from 1.1 or
  1.2 it also brings the SSH, firewall, kernel and Firefox settings of 1.3 (see the section on 1.3).

What the packages cannot change: a USB stick with an older ISO. Write the 1.4.1 ISO on it if you want the fixes in the live session.

Coming from 1.3 or earlier? Points 2 and 3 of the next section (Debian's sources over https, icons for new apps) are
not in these packages: do them too.

## Installed from 1.3: what 1.3.1 brings

**1. The fixed tools: `vaevictis-tools` 1.5.0.** The [1.3.1 release](https://github.com/vaevictisos/vaevictis-os/releases/tag/v1.3.1)
has it. Download it with `SHA256SUMS`, `SHA256SUMS.asc` and `vaevictis-release-key.asc` into one folder, then in that folder:

```bash
gpg --show-keys vaevictis-release-key.asc        # the fingerprint must be 0A41158C1DD6718D3D3FFED068486B39B2A99993
gpg --import vaevictis-release-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS           # must say: Good signature
sha256sum --ignore-missing -c SHA256SUMS         # each file you downloaded: OK
sudo apt install ./vaevictis-tools_1.5.0_all.deb
```

It replaces the VPN helper and window (a tunnel name must start with a letter or a digit) and the NVIDIA driver helper
(https in the source file it writes), each only if it is exactly a version VaeVictis shipped. On a system installed
from 1.0, 1.0.1 or 1.1 the NVIDIA driver helper is an older program and stays as it is: the package says it is "not a
version VaeVictis shipped", read it as "not one this package replaces". If you install the NVIDIA driver with it
later, run the command of point 2 again afterwards.

Switch the VPN off before you install the package: a tunnel whose name does not start with a letter or a digit (for example `_home`) no longer
shows in the VPN menu afterwards. Rename its file and it shows again:

```bash
sudo mv /etc/wireguard/_home.conf /etc/wireguard/home.conf
```

The same package also updates 1.1 and 1.2 systems: use it in place of `vaevictis-tools` 1.4.0 in the command of the
next section (and switch the VPN off first there too).

**2. Debian's sources over https.** One command changes `http://deb.debian.org` and `http://security.debian.org` to
https in every apt source file (also the one `vv-nvidia` wrote, if you installed the NVIDIA driver), then reloads the lists:

```bash
sudo sed -i -E 's#http://(deb|security)\.debian\.org#https://\1.debian.org#g' $(ls /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources 2>/dev/null) && sudo apt update
```

**3. Optional: icons for new apps (`vv-icone`).** Download `vv-icone` and `vv-icone.service` from the same release (they
are in `SHA256SUMS` too), then in that folder:

```bash
sudo install -m 0755 vv-icone /usr/local/bin/vv-icone
sudo install -m 0644 vv-icone.service /etc/systemd/user/vv-icone.service
sudo systemctl --global enable vv-icone.service
```

Log out and back in. It runs at every login as each user, never as root (what it does, and how to undo it:
the top of `/usr/local/bin/vv-icone`). To take it away: `vv-icone --remove` as each user, then
`sudo systemctl --global disable vv-icone.service` and remove the two files.

## Installed from 1.1 or 1.2: what 1.3 brings, as three packages

The [1.3 release](https://github.com/vaevictisos/vaevictis-os/releases/tag/v1.3) has them. Download them with
`SHA256SUMS`, `SHA256SUMS.asc` and `vaevictis-release-key.asc` into one folder, then in that folder:

```bash
gpg --show-keys vaevictis-release-key.asc        # the fingerprint must be 0A41158C1DD6718D3D3FFED068486B39B2A99993
gpg --import vaevictis-release-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS           # must say: Good signature
sha256sum --ignore-missing -c SHA256SUMS         # each package: OK
sudo apt install ./vaevictis-tools_1.4.0_all.deb ./vaevictis-hardening_1.3.0_all.deb ./vaevictis-desktop_1.3.0_all.deb
```

Then log out and back in. Read what they print: each one says what it changed and what it left alone.

- **`vaevictis-tools` 1.4.0**: the VPN helper fixes of 1.3 (every value of the copy WireGuard reads written again and
  checked a second time; one server per config; a config that sends all traffic through the tunnel must have a DNS server reached
  through it)
  and the VPN window in the VaeVictis colours. Same rules as before: a copy is replaced only if it is exactly
  a version VaeVictis shipped.
- **`vaevictis-hardening` 1.3.0**: the SSH, firewall, kernel and Firefox settings of 1.3, each file replaced only if it is
  exactly the one the 1.1 or 1.2 image installed (a file you changed is left alone, with a message):
  SSH accepts **ed25519 keys only** (no RSA), without sftp, post-quantum key exchange first; the firewall opens the SSH port
  only while SSH runs, at most 4 new SSH connections a minute from one address; the strict reverse-path filter applies
  to the VPN tunnel and the virtual networks (NetworkManager keeps the connection to the internet loose, on purpose); Firefox gets the system policies, only if it has none. **If any authorized key on the computer is not ed25519,
  the SSH settings are not changed** (nor with certificates or an `AuthorizedKeysCommand`), so nobody is locked out: make an ed25519 key on the computer you connect from
  (`ssh-keygen -t ed25519`, do not use RSA), put it in `authorized_keys` in place of the old one, then
  `sudo dpkg-reconfigure vaevictis-hardening`. Replaced files: `/var/lib/vaevictis-hardening/backup/`.
- **`vaevictis-desktop` 1.3.0**: the look of 1.3, from Debian packages it installs (Papirus icons, Blur my Shell, Ptyxis):
  the VaeVictis-Dark icons and GNOME's dark style as defaults (a choice a user already made in Settings stays), Blur my
  Shell switched on by default, the new boot menu and the boot screens at the monitor's own resolution if the menu is still
  the one VaeVictis installed (a resolution setting of your own in `/etc/default/grub` is kept). GNOME Terminal stays until you remove it (`sudo apt remove gnome-terminal`). Removing this
  package removes the icons and the defaults; the boot menu stays.

What the packages cannot change: the boot options and the partitions chosen when you installed. Those are the same in 1.3.

## Installed from 1.1: the last fixes, and removing the repository

1.1 trusts the closed repository. Its last fixes are three packages in the
[1.2 release](https://github.com/vaevictisos/vaevictis-os/releases/tag/v1.2). Download them with `SHA256SUMS`,
`SHA256SUMS.asc` and `vaevictis-release-key.asc` into one folder, then in that folder:

```bash
gpg --show-keys vaevictis-release-key.asc        # the fingerprint must be 0A41158C1DD6718D3D3FFED068486B39B2A99993
gpg --import vaevictis-release-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS           # must say: Good signature
sha256sum --ignore-missing -c SHA256SUMS         # each package: OK
sudo apt install ./vaevictis-tools_1.3.0_all.deb ./vaevictis-aurora_1.1.3_all.deb ./vaevictis-archive-keyring_2026.10.18_all.deb
sudo apt purge vaevictis-archive-keyring         # the package is empty now: remove it too
```

What they do:

- **`vaevictis-tools` 1.3.0** puts the fixed VaeVictis tools in place of the copies the 1.1 image installed, at the same paths
  (the launchers, the polkit rule and the sudo rule expect them there): the app sandbox, the VPN manager and its helper, the VPN
  polkit rule, v-snap, the panic button, VaeVictis PDF and LinPaint+. A copy is replaced **only if it is exactly a version
  VaeVictis shipped**: a copy you changed is left alone (the package says so) and a missing tool is not added. The replaced
  copies are kept in `/var/lib/vaevictis-tools/backup/`; removing the package does not restore them.
- **`vaevictis-aurora` 1.1.3**: the fixed music player.
- **`vaevictis-archive-keyring` 2026.10.18** removes the repository's source entry, pin and key, so `apt update` no longer
  contacts it.

Only want to stop using the repository: `sudo apt purge vaevictis-archive-keyring` (**purge**, not remove: remove would leave
the source entry without its key, and `apt update` would report an error).

VaeVictis PDF is not in 1.2 (Debian's PDF viewer is there). On 1.1 it stays, fixed by `vaevictis-tools` 1.3.0. To remove it:

```bash
sudo rm /usr/local/bin/vv-pdf /usr/local/lib/vaevictis/vv-pdf /usr/share/applications/vv-pdf.desktop
```

A `.deb` file is not signed by itself: the signed `SHA256SUMS` of the release is what proves it is the published one. To look
inside before installing: `dpkg-deb -I FILE.deb` (description, dependencies) and `dpkg-deb -c FILE.deb` (the files).

## On 1.0 / 1.0.1, if you added the repository by hand

```bash
sudo apt purge vaevictis-archive-keyring         # only if you installed it ("is not installed" is fine)
sudo rm -f /etc/apt/sources.list.d/vaevictis.sources /etc/apt/sources.list.d/vaevictis-bootstrap.sources /etc/apt/keyrings/vaevictis.gpg
sudo apt update
```

What else of the newer releases you can apply yourself: [FROM-1.0.md](FROM-1.0.md).

## Build the packages yourself

```bash
bash packaging/tools/build.sh                 # from the repository root; each writes dist/
bash packaging/aurora/build.sh
bash packaging/archive-keyring/build.sh
```

The builds are repeatable: with the same `SOURCE_DATE_EPOCH` the files are byte for byte the same (without it the date of the
last commit is used, so the contents are the same but the file differs). For example the published Aurora 1.1.0:
`SOURCE_DATE_EPOCH=1791624000 bash packaging/aurora/build.sh` gives SHA-256
`6b81d6973b155c6db153fca629e419e5149071ec5768aedc86547387fd49b37b` (checked on Ubuntu 24.04 and Debian 13).

## A new ISO

Only for fresh installs. Existing installations do not need it: Debian keeps them up to date.
