# Changelog

© TECHCLIN · VPS-AUTOSCRIPT — terminal and Telegram, no web panel.
Newest first.

## v1.0.2

*2026-12-14 — faster connections*

- **gRPC now works on 443 and 80**, as well as 2053. The new links
  are on every VMess, VLESS and Trojan card. Port 80 has no TLS, and
  some new apps refuse plain VLESS/Trojan there — use 443 or VMess.
- **gRPC upload is faster**, and new Xray connections start faster.
- **SSH payload and SSH-WS connect faster.** The old fixed waiting
  time before answering is gone.
- **Less freeze during heavy use.** Server network tuning that was
  not really applied before is now applied. Your speed still depends
  on your network provider.
- **SSH-WS uses much less CPU.**
- **DNSTT is faster and uses less CPU.** It now lands on OpenSSH;
  SSH-WS stays on Dropbear. Accounts, domain and public key are the
  same, but your app may ask once about the new SSH host key.
- **DNSTT MTU choice:** 1231 (default), 1232, 1024 or 512. 1231
  stops some networks rejecting DNSTT queries.
- DNSTT screens now show only OpenSSH sessions.
- The coloured banner is back on OpenSSH tunnel ports 2222/2223.
  Port 22 stays plain.
- Fixes: a UDP gateway leak, gRPC IP limits now count your real
  address, Xray blocks private addresses even when given a domain
  name, and updates restart the Telegram bot so its menus are not
  left old.
- Nothing was removed. All old ports, paths and links still work.

## v1.0.1

*2026-12-13 — new headers*

- **© TECHCLIN headers**, with the script version shown clearly on
  the terminal, Telegram and installer.
- The default SSH banner now says © TECHCLIN. A banner you edited
  yourself is kept.
- Added a test so code Ubuntu 22.04 cannot run cannot ship again.

## v1.0.0

*2026-12-13 — first versioned release*

- **Update, repair and rollback** from System & Tools, with a backup
  taken first. Rollback keeps accounts, settings and certificates,
  but it is not a full snapshot.
- Xray: VMess, VLESS, Trojan and Shadowsocks, WebSocket and gRPC.
- SSH: OpenSSH, Dropbear, SSH-WS, SSH-SSL and any payload.
- Hysteria2, DNSTT, OpenVPN, UDP gateway and SOCKS5.
- Accounts with quota, IP/session limits, expiry and trials.
- Terminal menu and Telegram panel, with all 19 System & Tools
  options on both.
- Free Let's Encrypt certificate, BBR, fail2ban, firewall, backup
  and restore, speedtest and auto reboot.
- Ubuntu 22.04, 24.04 and 26.04, x86_64.
