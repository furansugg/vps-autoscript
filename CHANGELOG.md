# Changelog

© TECHCLIN · VPS-AUTOSCRIPT — terminal and Telegram, no web panel.
Newest first.

## v1.0.5

*2026-12-17 — Hysteria2 updated, more systems supported*

- **Hysteria2 v2.14.1.** Fixes leaks after failed logins and when
  port-hopping connections close, so a busy server stays healthy.
- **Ubuntu 20.04 and Debian 10, 11, 12 and 13 now work too**
  (Ubuntu 22.04, 24.04 and 26.04 as before). Old systems like
  Ubuntu 20.04 and Debian 10/11 no longer get security updates,
  so a newer system is safer where you can choose.
- **SSH payload, both ways.** Any payload works whether your app
  waits for the 101 response or starts SSH straight away with no
  response.
- **Dropbear version menu** (SSH menu): 2019.78 default (more stable in our tests), short menu with Older versions and Newer versions submenus, Latest (system) selectable. 2019.78 is old, has no ed25519 host key and misses later security fixes, with a warning.
- **Step-by-step installer screens** on a terminal; the full log is still saved on the server.
- **OpenVPN payload works too.** The same any-payload on 443/80 now routes OpenVPN apps to OpenVPN and SSH apps to SSH automatically; /ovpn-ws stays real WebSocket.
- **Web panel loads on OpenVPN.** The panel sits on the server's own public IP, which OpenVPN clients silently dropped, and some apps/browsers bypass tunnel DNS. Now traffic to the server IP goes direct while everything else stays in the VPN, so the panel loads while connected. Just disconnect and reconnect OpenVPN; downloading the fresh profile also works.
- Same ports, paths, links, menus and accounts as before, and your
  Hysteria links keep working as they are.

## v1.0.4

*2026-12-16 — a bad download cannot break a working server*

- **Safer installs and updates.** Each part of the script is now
  downloaded and checked first, and only then put in place. If your
  connection cuts halfway, the working files already on the server
  stay exactly as they were — just run the install again.
- The Xray installer download is checked before it runs, so an
  incomplete download stops there instead of running.
- Nothing else changed. All ports, paths, links and menus are the same.

## v1.0.3

*2026-12-16 — all ports open, and a Ports menu*

- **All ports are open by default, TCP and UDP.** Install another app
  on any free port and it is reachable from outside, with no firewall
  change. Updating an older install opens it too.
- **New Ports menu** (System & Tools → 3. Ports, terminal and
  Telegram): view the current ports, open all ports not used by the
  script, close them all, or open/close one specific port. Incoming
  TCP + UDP together; outgoing always stays open, or tunnels and
  updates would break. Your choice is saved, so updates keep it.
- Script ports always stay open and cannot be changed there, and
  incoming UDP 20000–30000 still goes to Hysteria2.
- Plain warning: with all ports open, an app that listens on a public
  address is reachable from the internet, so give it a strong
  password. fail2ban stays on, this script's internal services stay
  private on loopback, and a firewall in your VPS provider's panel is
  outside this script.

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
