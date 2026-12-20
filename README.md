# © TECHCLIN · VPS-AUTOSCRIPT

`vps-autoscript` — the terminal + Telegram edition, no web panel.

A full tunnel server for **Ubuntu 20.04, 22.04, 24.04 or 26.04, or Debian 10, 11, 12 or 13 (x86_64)** — Xray,
SSH, Hysteria2, DNSTT and OpenVPN, all managed from one simple menu.

This is the [`hardening` branch](https://github.com/furansugg/vps-autoscript/tree/hardening)
of a fork of [techclin/vps-autoscript](https://github.com/techclin/vps-autoscript).
It is **unreleased and for staging**. Use a fresh, dedicated VPS; do not
overlay this branch on an existing upstream installation.

**Other editions** — install only one per VPS, they use the same ports and files:

- [UNIFIED VPS](https://github.com/techclin/unified-vps-panel) (`unified-vps-panel`) — this, plus a web panel
- [UNIFIED VPS GLOBAL](https://github.com/techclin/unified-vps-panel-multi-language) (`unified-vps-panel-multi-language`) — the web-panel edition, in 14 languages

## Features

- **Xray** — VMess, VLESS, Trojan and Shadowsocks. WebSocket and gRPC
  are TLS-only, with gRPC on 443 and 2053. Shadowsocks also supports its
  own encrypted transport on 8388.
- **SSH** — OpenSSH, Dropbear, SSH-WebSocket, SSH-SSL, and **any payload**:
  any method, any path, any Host, one request or many pipelined together
  (DarkTunnel, HTTP Injector, HTTP Custom style).
- **Hysteria2** — UDP 443, UDP 53, and port hopping 20000–30000. The
  client verifies the certificate for the configured domain.
- **DNSTT** — real DNS tunnel to OpenSSH, sharing UDP 53 with Hysteria2.
  (SSH-WS stays on Dropbear.)
  Needs two DNS records (below).
- **OpenVPN** — TCP and UDP 1194, with HTTPS `.ovpn` download links.
  OpenVPN management and SOCKS5 are local-only. UDP gateway (udpgw) is
  available through the SSH tunnel.
- **Accounts** — you choose the username and password. Quota, IP/device
  limits, expiry, trial accounts, online users. SSH GB quota is real
  per-session traffic, enforced within about a second; raising a maxed
  account's quota or renewing an expired one switches it back on.
- **Banner Message** — coloured SSH welcome/rules banner, HTML for tunnel
  apps and plain text for terminal SSH. View, edit, reset, enable or disable.
- **Auto Reboot** — off by default: every 6, 12 or 24 hours, or every
  30 days, with timezone, next reboot and countdown.
- **Tools** — backup and restore, change domain, fix cert, bandwidth,
  ports, restart, update, uninstall, and the **official Speedtest.net by
  Ookla** test with the real result URL. Ookla's CLI is proprietary
  (downloaded from Ookla, not in this repo); running a test accepts
  Ookla's licence and GDPR terms.
- Free Let's Encrypt certificate, renewed automatically. Also sets up
  BBR, fail2ban and vnStat. Incoming traffic outside the script ports
  is denied by default.

## What you need

- A fresh VPS with **Ubuntu 20.04, 22.04, 24.04 or 26.04, or Debian 10, 11, 12 or 13, x86_64**
- Root access
- A domain already pointed to the VPS IP (an `A` record)
- A provider firewall allowing only the ports you need, and console access
  in case an SSH or firewall change interrupts a session. ACME HTTP
  certificate issuance and renewal use port 80.

## Screenshots

Terminal menu and Telegram panel (domain and IP blurred):

| Terminal menu | Telegram panel |
|---|---|
| ![Terminal menu](docs/images/terminal-menu.svg) | ![Telegram panel](docs/images/telegram-panel.svg) |

## Install

On a disposable staging VPS, make a snapshot first. Prefer a supported
OS with current security updates. Clone and review the branch before
running the installer as root; it asks for your domain.

```bash
git clone --branch hardening https://github.com/furansugg/vps-autoscript.git
cd vps-autoscript
# Review the checked-out commit before running: sudo bash install.sh
```

**Versions and updates** — this branch uses its own edition and manifest.
There are no managed updates until the fork publishes a staging-tested
release. The installer changes live system services and packages, so a
backup of panel state is not a replacement for a VPS snapshot.

## Manage it

Type `menu`. Every protocol has its own submenu: create, trial, renew,
delete, check login, member list, quota and limits, lock, kick, expired
accounts. A green dot means the service is running *and* its ports are
listening; amber is partly up, red is down.

There is also an optional **Telegram panel** (allowlisted admins in private
chats only) — buttons, not
commands: dashboard, every protocol, accounts, online users, status,
backup and **all 19 System & Tools options in terminal order**, from
service status and Speedtest to change domain, update and uninstall.
SlowDNS shows its real status and the same refusal as the terminal where
UDP 53 belongs to Hysteria2/DNSTT. Set the panel up from the menu.

## Ports

| Service | Ports |
|---|---|
| TLS (Xray WS, SSH payload/WS) | 443, 8443, 2096, 2087 |
| Plain listener (SSH payload/WS, OpenVPN-WS, ACME) | 80, 8080, 8880 |
| Xray gRPC | 443, 2053 (TLS) |
| Shadowsocks direct | 8388 TCP/UDP |
| OpenSSH | 22, 2222, 2223 |
| Dropbear | 109, 143 |
| SSH-SSL | 445, 777 |
| OpenVPN | 1194 TCP/UDP |
| UDP gateway | 7100, 7200, 7300 (in the tunnel) |
| SOCKS5 | 1080 (loopback only) |
| Hysteria2 | UDP 443, UDP 53, UDP 20000–30000 (hopping) |
| DNSTT | UDP 53 (shared with Hysteria2) |

Fresh installs allow script ports only, with a default deny on other
incoming traffic. **System & Tools → 3. Ports** (terminal or Telegram)
can add or remove exceptions for other ports, and preserves a saved
choice on rerun. It does not close the script's public ports. Use the
provider firewall to limit those as well, and restrict administrative SSH
to trusted addresses and keys. Outgoing traffic and routing for OpenVPN
are not isolated by the incoming policy.

Xray paths: `/vmess`, `/vless`, `/trojan`, `/ss`. SSH-WS: `/ssh-ws`.
OpenVPN-WS: `/ovpn-ws`. The plain listeners do not route Xray or serve
OpenVPN profile downloads. Re-export any old non-TLS Xray links and old
Hysteria2 links before sharing them with users.

## DNSTT setup

DNSTT is off until you add two DNS records. For `vpn.example.com`:

```text
A    tns.vpn.example.com  ->  your VPS IP
NS   t.vpn.example.com    ->  tns.vpn.example.com
```

No AAAA record, and nothing else under `t.vpn.example.com`. Then `menu` →
**DNSTT** → Setup / reconfigure, or **Setup DNSTT** in Telegram.
Hysteria2 on UDP 53 works without these records.

**DNSTT MTU** defaults to **1231**, because it works with resolvers that
advertise 1231. 1232 carries 1 byte more per response, but queries from
those resolvers are rejected; 1024 and 512 are slower compatibility
fallbacks. Change it in the DNSTT menu if you want — clients need no
matching setting, and an MTU you saved explicitly is never overridden.
A short `t.` domain helps upload, and using several resolvers at once is
a phone-app setting, not a server one.

## Good to know

- **Use strong passwords.** SSH is reachable on 443 and 80, so scanners
  will find it. Delete or replace the seeded `admin` Xray accounts.
- **Backups contain account secrets.** Keep local backups private. Offsite
  uploads require a named rclone `crypt` remote. Restore only backups you
  trust after reconciling any locally managed SSH accounts the backup
  omits. The destination keeps its download token and upload destination.
- **Many IPs, one phone.** CGNAT mobile networks give one phone many IPs, so
  Check login can show several IPs even with a limit of 1. The limit only
  acts when different networks use the account at the same time.
- **QUIC block (optional, off by default)** can block QUIC inside Xray only,
  forcing YouTube and similar apps to TCP. Hysteria2, DNS, calls and games
  are not affected.
- **SSH quota** counts SSH traffic (including payload, WS, SSL and DNSTT).
  OpenVPN and SOCKS5 are not counted. Shared state writes are not
  transactional across all panel and quota processes; don't use these
  counters as a billing ledger.
- **Not full tenant isolation.** SSH forwarding and VPN egress need
  separate network policy before allowing untrusted tenants.
- A carrier can still block UDP or check that port 53 is real DNS. DNSTT is
  actually DNS — and slow, like all DNS tunnels.

## Contact and support

- **Questions, test reports and help:** [Telegram group](https://t.me/+KfbiD7eYYME5Y2Y0)

- **Free forever.** If it saved you money, a tip helps keep it maintained:

  - **Binance ID:** `383887370`
  - **Plasma:** `@clin`

- A star ⭐ and a test report help just as much.

## Licence

Copyright (C) 2026 techclin. GPLv3, see [LICENSE](LICENSE): use it, change
it, share it, but your version must stay open source under the same licence.

Upstream tools keep their own licences: Hysteria2 is MIT, DNSTT is CC0, Xray
and the OS packages are under their own licences. The Ookla Speedtest
CLI is proprietary, downloaded from Ookla at install time (pinned by hash),
never bundled in this repo.

Dropbear defaults to **Latest (system)**, the distro package. Older builds
remain selectable for compatibility, but may lack security fixes.
