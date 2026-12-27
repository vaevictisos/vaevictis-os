# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Use GitHub's **private vulnerability reporting**: the "Report a vulnerability" button on the Security tab of this repository.

Please include: what you found, the VaeVictis version (`cat /etc/os-release` or the ISO file name), and steps to reproduce.
Please give a reasonable time to fix it before you publish. This is a one-person, best-effort project: there is no formal
response time, but reports are read and answered.

## Scope

In scope: the scripts and programs in this repository (installer, `vv-*` tools, VPN manager and its privileged helper, the
sandbox of the desktop programs, `v-snap`, the boot menu password, the Debian packages built here, firewall rules and
hardening settings), and mistakes in how the ISO is assembled (for example a file that should not be in the image).

Out of scope: vulnerabilities in Debian packages themselves (report them to Debian), attacks that need an already-compromised root, and
the documented limits in [THREAT-MODEL.md](THREAT-MODEL.md).

## Supported versions

Fixes go into the latest release, on a best-effort basis, with no guaranteed response time. When a fix can also reach installed systems, it comes as a package of that release, so far for systems installed from 1.1 on ([docs/UPDATING.md](docs/UPDATING.md)); there is no promise that every fix will. 1.0 and 1.0.1 (and their HIDS) receive no fixes beyond [docs/FROM-1.0.md](docs/FROM-1.0.md). See [DISCLAIMER.md](DISCLAIMER.md).

## Code review welcome

The code has not been audited by an independent third party: a professional audit costs thousands of euros, which a hobby
project with no income cannot afford. It was reviewed with AI tools: in October 2026 with Lumo 2.0 Max by Proton and Argon by
Google (the problems confirmed were fixed in 1.2), in December 2026 with Claude Opus 5.5 Extra by Anthropic (fixed in 1.4). For 1.4.1
the programs were also attacked for real, in virtual machines, by an AI assistant (Claude Opus 5.6 by Anthropic): that found holes the reviews
had missed, and the attacks are now in [tests/](tests/README.md). See the [changelog](CHANGELOG.md). That is not an independent security audit: AI reviews miss problems and report problems that do not exist. Reviews of the parts that run as root are especially
welcome: `build/vv-vpn-helper`, `build/vaevictis_install.sh`, `build/v-snap`, `build/vv-grub-password`, `build/vv-panic-action`,
and the sandbox `build/vv-sandbox`. Report anything security-relevant privately, as described above.

## Verifying releases

Each release ships a `SHA256SUMS` file, its detached GPG signature `SHA256SUMS.asc` (when signed), the package list and an SBOM
(CycloneDX). Check them before you install.
