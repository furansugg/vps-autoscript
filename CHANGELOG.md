# Changelog

Released versions of **© TECHCLIN · VPS-AUTOSCRIPT**
(`vps-autoscript`, terminal + Telegram, no web panel).
`versions.json` on main is the release manifest the update check reads; a version is only released once it is in there. See
[RELEASING.md](RELEASING.md) for how versions are numbered and cut.

## v1.0.1

- **© TECHCLIN headers, with the version up front.** The terminal menu
  opens with the VPS art and TECHCLIN block letters beside it, the
  edition name **VPS-AUTOSCRIPT** and a prominent `[ v1.0.1 ]` badge —
  plainer branding on a narrower terminal, no big art at all on a phone,
  and nothing clipped at any width. Submenus, the installer, the
  Telegram dashboard and System & Tools, system information and the
  version/update screens carry the same name and badge. An install with
  no version marker still says `[ version unknown ]`, never a guessed
  number. Display only: the internal edition id, state, services, files
  and update/rollback checks are unchanged.
- The default SSH banner now reads **© TECHCLIN**. An untouched old
  default is upgraded on rerun; a banner you edited yourself is kept
  exactly as it was, and a disabled one stays disabled.
- A Python 3.10 syntax guard in the tests, so code the Ubuntu 22.04
  interpreter would reject cannot ship again.

## v1.0.0

The first versioned release: everything the script already does, now with
a version on it.

- **Versioning, update checking and rollback.** A verified install records
  its edition, version, installer hash and time. System & Tools →
  **Update script** (terminal and Telegram) shows the installed version,
  checks the released versions, and offers an update, a repair/reinstall
  of the same release, or a rollback to a previous release. The installer
  always comes from that release's exact commit, verified against the
  manifest hash, with an automatic backup first. Also `menu version`,
  `menu update`, `menu rollback`. Rollback reruns the older installer
  keeping accounts, settings and certificates — it is not a snapshot, and
  Ubuntu packages are not downgraded.
- **Xray** — VMess, VLESS, Trojan and Shadowsocks over WebSocket (TLS and
  non-TLS) and gRPC, Shadowsocks direct on 8388.
- **SSH** — OpenSSH, Dropbear, SSH-WebSocket, SSH-SSL, and any payload on
  every HAProxy port.
- **Hysteria2** — UDP 443, UDP 53, and port hopping 20000–30000, all at
  once.
- **DNSTT** DNS tunnel sharing UDP 53, **OpenVPN** TCP/UDP 1194 with
  `.ovpn` downloads, UDP gateway and SOCKS5.
- **Accounts** — chosen usernames and passwords, quota, IP/device/session
  limits, expiry, trials, online users, real per-session SSH GB quota.
- **Panels** — the terminal menu and an admin-only Telegram panel with all
  19 System & Tools options in terminal order.
- Banner Message, Auto Reboot (6h/12h/24h/30d), backup and restore,
  change domain, certificate tools, official Ookla Speedtest, free Let's
  Encrypt certificate, BBR, fail2ban, vnStat and a firewall.
- Ubuntu 22.04, 24.04 and 26.04, x86_64.
