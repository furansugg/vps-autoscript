"""System & Tools alignment tests: fake state, mocked subprocess/systemd.

Nothing here restarts, updates, uninstalls, touches TLS or talks to a
network. The one real child process is `python3 -c print(...)`, to prove
a detached job's log captures child output as well as manage.py's own.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = tempfile.mkdtemp(prefix="system-tools-test-")
os.environ.update({
    "VPS_AUTOSCRIPT_TEST": "1",
    "VPS_AUTOSCRIPT_ETC_DIR": TMP,
    "VPS_AUTOSCRIPT_STATE": os.path.join(TMP, "state.json"),
    "VPS_AUTOSCRIPT_MANAGE": str(ROOT / "manage.py"),
    "VPS_AUTOSCRIPT_PANEL_AUTH": os.path.join(TMP, "web-panel.json"),
    "VPS_AUTOSCRIPT_UNINSTALL_LOG": os.path.join(TMP, "uninstall.log"),
    "VPS_AUTOSCRIPT_NO_GEO": "1",
})
pathlib.Path(TMP, "state.json").write_text(json.dumps(
    {"version": 2, "domain": "example.com", "ssh": [], "xray": [],
     "hysteria": [], "dnstt": {}}))


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


manage = load("manage_under_test", "manage.py")
telegram = load("telegram_under_test", "telegram_bot.py")

EXPECTED = [
    ("service-status", "Service status", ""),
    ("restart-services", "Restart services", ""),
    ("ports", "Ports", ""),
    ("system-information", "System information", ""),
    ("bandwidth", "Bandwidth", "vnstat"),
    ("speedtest", "Speedtest (Ookla)", "official"),
    ("speedtest-history", "Speedtest history", "last 20"),
    ("change-domain", "Change domain", ""),
    ("fix-tls-certificate", "Fix TLS certificate", ""),
    ("renew-tls-certificate", "Renew TLS certificate", ""),
    ("cloudflare-dns", "Cloudflare DNS", "your token"),
    ("clear-cache", "Clear cache", ""),
    ("clear-logs", "Clear logs", ""),
    ("speed-limit", "Speed limit", "tc"),
    ("autokill-multi-login", "Autokill multi-login", ""),
    ("quic-block", "QUIC block", "Xray streaming"),
    ("slowdns", "SlowDNS", "status/setup"),
    ("update-script", "Update script", "from GitHub"),
    ("uninstall", "Uninstall", "danger"),
]


# Structured fixtures, shared by the terminal and Telegram styled
# tests: both panels render manage.py's helpers, so both are fed the
# same data here. example.com and a documentation IP only.
SERVICE_REPORT = [
    {"label": "Xray", "state": "green", "optional": False,
     "detail": "active, and its ports/runtime check passed",
     "units": ["xray"], "any_of_units": [], "ports": ["tcp 8388"],
     "files": []},
    {"label": "SSH-SSL", "state": "green", "optional": False,
     "detail": "active, and its ports/runtime check passed",
     "units": [], "any_of_units": ["vps-autoscript-stunnel", "stunnel4"],
     "ports": ["tcp 445", "tcp 777"], "files": []},
    {"label": "nginx", "state": "amber", "optional": False,
     "detail": "something is up, but the full functional check "
               "did not pass",
     "units": ["nginx"], "any_of_units": [],
     "ports": ["tcp 2053", "tcp 10080"], "files": []},
    {"label": "Hysteria", "state": "red", "optional": False,
     "detail": "nothing in its functional check is up",
     "units": ["vps-autoscript-hysteria"], "any_of_units": [],
     "ports": ["udp 443"], "files": []},
    {"label": "DNSTT", "state": "off", "optional": True,
     "detail": "not enabled; optional", "units": [], "any_of_units": [],
     "ports": [], "files": []},
]
PORTS = [
    {"protocol": "tcp", "ports": "443/8443", "what": "HAProxy TLS",
     "mark": "up"},
    {"protocol": "tcp", "ports": "127.0.0.1:7100/7200/7300",
     "what": "udpgw gateway, TCP (through the tunnel)",
     "mark": "not listening"},
    {"protocol": "udp", "ports": "443", "what": "Hysteria2 direct (QUIC)",
     "mark": "off"},
    {"protocol": "udp", "ports": "20000-30000",
     "what": "Hysteria2 port hopping (iptables redirect)",
     "mark": "not checked"},
]
SYSTEM_INFO = {
    "edition": "vps-autoscript",
    "installed": {"edition": "vps-autoscript", "version": "1.0.0",
                  "installer_sha256": "a" * 64,
                  "installed_at": "2026-01-01T00:00:00Z",
                  "known": True, "note": ""},
    "domain": "example.com", "os": "Ubuntu 24.04.5 LTS",
    "kernel": "6.8.0-generic", "machine": "x86_64",
    "cpu_model": "AMD EPYC", "cpu_count": 2,
    "memory": {"total": 2 * 1024 ** 3, "available": 1024 ** 3,
               "swap": 0},
    "disk": {"used": 5 * 1024 ** 3, "total": 25 * 1024 ** 3,
             "free": 20 * 1024 ** 3},
    "uptime": "3 days, 4:05:06", "load": [0.10, 0.20, 0.30],
    "accounts": {"ssh": 3, "vmess": 1, "vless": 2, "trojan": 0,
                 "shadowsocks": 1, "hysteria": 2, "xray": 4,
                 "disabled": 1},
    "tcp_listening": [22, 443], "tcp_missing": [2053],
    "udp_listening": [443], "hysteria_unit": "active",
    "udp443_listening": True, "udp53_unit": "active",
    "dnstt_unit": "not installed", "dnstt_domain": None,
    "hopping_redirect": True, "vnstat": "",
}
BANDWIDTH = {"totals": (3 * 1024 ** 3, 1024 ** 3, 40 * 1024 ** 3,
                        10 * 1024 ** 3),
             "source": "vnstat",
             "detail": "\n".join(f"eth0 line {n}" for n in range(30)),
             "interfaces": []}
GROUPS = [(1, "Status & performance", 1, 7),
          (2, "Domain & TLS", 8, 11),
          (3, "Maintenance & controls", 12, 17),
          (4, "Script & danger", 18, 19)]


def fake_backends(mg):
    """Patch every read a panel screen needs; returns the patchers."""
    def printer(text):
        return lambda *a, **k: print(text)
    slow = {"script_present": True, "script_path": "/x/slowdns-setup.sh",
            "udp53_listening": True, "units": {}, "setup_possible": False,
            "refusal": "UDP 53 is the Hysteria/DNSTT multiplexer",
            "note": mg.SLOWDNS_NOTE}
    patches = [
        mock.patch.object(mg, "_service_states", return_value={"Xray": "green"}),
        mock.patch.object(mg, "ports_status", return_value=list(PORTS)),
        mock.patch.object(mg, "system_information",
                          return_value=dict(SYSTEM_INFO)),
        mock.patch.object(mg, "bandwidth_status",
                          return_value=dict(BANDWIDTH)),
        mock.patch.object(mg, "server_ipv4", return_value="192.0.2.1"),
        mock.patch.object(mg, "_cert_days", return_value=42),
        mock.patch.object(mg, "speedtest_history", return_value=[]),
        mock.patch.object(mg, "last_speedtest", return_value=None),
        mock.patch.object(mg, "slowdns_status", return_value=slow),
        mock.patch.object(mg, "slowdns", printer("SlowDNS status")),
    ]
    for patcher in patches:
        patcher.start()
    return patches


class Base(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(manage.SYSTEM_JOBS_DIR, ignore_errors=True)
        self.addCleanup(lambda: shutil.rmtree(
            manage.SYSTEM_JOBS_DIR, ignore_errors=True))

    def job_record(self, tool="clear-cache", **kw):
        record = {"id": "a" * 16, "tool": tool,
                  "label": manage.system_tool(tool)[2], "params": {},
                  "surface": "web", "state": "running",
                  "created": time.time(), "finished": None, "error": "",
                  "boot_id": manage._boot_id(), "delay": 0}
        record.update(kw)
        manage._write_system_job(record)
        return record


class RegistryAndValidators(Base):
    def test_registry_is_the_terminal_19(self):
        self.assertEqual([(t, l, h) for t, l, h, _k in manage.SYSTEM_TOOLS],
                         EXPECTED)

    def test_terminal_menu_uses_registry(self):
        source = (ROOT / "manage.py").read_text()
        self.assertIn("SYSTEM_TOOL_GROUPS", source)
        self.assertIn("def _system_menu(state):", source)
        telegram_source = (ROOT / "telegram_bot.py").read_text()
        # One registry: Telegram pages manage.py's groups, never a copy.
        self.assertIn("mg.system_groups()", telegram_source)
        self.assertNotIn("SYSTEM_TOOL_GROUPS = ", telegram_source)

    def test_autokill_typo_never_disables(self):
        with mock.patch.object(manage, "system_run") as run:
            for bad in ("enabel", "on", "yes", "", "disable "):
                with self.assertRaises(manage.ManageError):
                    manage.autokill_settings(bad)
            run.assert_not_called()

    def test_speed_limit_rejects_non_finite_and_negative(self):
        state = manage.load_state()
        for bad in (float("inf"), float("-inf"), float("nan"), -1, 0,
                    "inf", "nan", None, "fast"):
            with self.assertRaises(manage.ManageError):
                manage.limit_speed(state, "set", bad)

    def test_bandwidth_empty_vnstat_says_so(self):
        import contextlib, io
        out = io.StringIO()
        with mock.patch.object(manage, "TEST_MODE", False), \
                mock.patch.object(manage.shutil, "which",
                                  return_value="/usr/bin/vnstat"), \
                mock.patch.object(manage.subprocess, "run",
                                  return_value=subprocess.CompletedProcess(
                                      [], 0, "", "")), \
                contextlib.redirect_stdout(out):
            manage.bandwidth()
        self.assertIn("vnstat has no data yet", out.getvalue())

    def test_cloudflare_token_parameter_never_in_result(self):
        calls = []
        def api(token, method, path, payload=None, opener=None):
            calls.append((token, method, path))
            if path.startswith("/zones?name="):
                return [{"id": "z", "name": "example.com"}]
            if method == "GET":
                return [{"id": "1"}, {"id": "2"}]
            return {}
        with mock.patch.object(manage, "_cloudflare", api), \
                mock.patch.object(manage, "server_ipv4",
                                  return_value="8.8.8.8"):
            result = manage.cloudflare_dns(manage.load_state(),
                                           token="SECRET-TOKEN")
        self.assertEqual(result["action"], "updated")
        self.assertEqual(result["other_records"], 1)
        self.assertNotIn("SECRET-TOKEN", json.dumps(result))
        self.assertTrue(all(c[0] == "SECRET-TOKEN" for c in calls))

    def test_slowdns_refusal_and_legacy_password_by_env(self):
        state = manage.load_state()
        with mock.patch.object(manage, "unit_exists", return_value=True):
            with self.assertRaises(manage.ManageError) as ctx:
                manage.slowdns(state, "setup", ns="t.example.com",
                               password="pw")
            self.assertIn("multiplexer", str(ctx.exception))
        seen = {}
        def fake_run(cmd, **kw):
            seen.update(cmd=cmd, kw=kw)
            return subprocess.CompletedProcess(cmd, 0, "up", "")
        with mock.patch.object(manage, "unit_exists", return_value=False), \
                mock.patch.object(manage.os, "access", return_value=True), \
                mock.patch.object(manage, "system_run", fake_run):
            out = manage.slowdns(state, "setup", ns="t.example.com",
                                 password="SECRET-PW")
        self.assertEqual(out, "up")
        self.assertNotIn("SECRET-PW", seen["cmd"])
        self.assertEqual(seen["kw"]["env"]["SLOWDNS_PASSWORD"], "SECRET-PW")


class JobRunner(Base):
    def test_start_is_detached_params_by_file_and_exclusive(self):
        with mock.patch.object(manage.subprocess, "run",
                               return_value=subprocess.CompletedProcess(
                                   [], 0, "", "")) as run, \
                mock.patch.object(manage, "check_new_domain",
                                  return_value="example.com"):
            record = manage.start_system_job(
                "change-domain", {"domain": "new.example.com"},
                surface="telegram")
            with self.assertRaises(manage.ManageError):
                manage.start_system_job("clear-cache")
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[0], "systemd-run")
        self.assertIn("--collect", cmd)
        self.assertIn("--no-block", cmd)  # else systemd-run waits for the job
        self.assertIn("--service-type=oneshot", cmd)
        self.assertEqual(cmd[-3:], ["system-job", "run", record["id"]])
        self.assertNotIn("new.example.com", cmd)
        saved = manage.system_job(record["id"])
        self.assertEqual(saved["params"], {"domain": "new.example.com"})
        self.assertEqual(oct(os.stat(
            manage._system_job_paths(record["id"])[0]).st_mode)[-3:], "600")

    def test_secrets_and_unknown_tools_cannot_be_jobs(self):
        for tool, params in (("cloudflare-dns", {"token": "x"}),
                             ("clear-cache", {"token": "x"}),
                             ("speedtest", {}), ("nope", {})):
            with self.assertRaises(manage.ManageError):
                manage.start_system_job(tool, params)

    def test_worker_captures_child_output_and_reports_done(self):
        self.job_record()
        def fake():
            print("own output")
            subprocess.run([sys.executable, "-c", "print('child output')"])
        with mock.patch.object(manage, "clear_cache", fake):
            self.assertEqual(manage.run_system_job("a" * 16), 0)
        record = manage.system_job("a" * 16)
        self.assertEqual(record["state"], "done")
        self.assertIn("own output", record["log_tail"])
        self.assertIn("child output", record["log_tail"])

    def test_worker_failure_and_interrupted(self):
        self.job_record()
        with mock.patch.object(manage, "clear_cache",
                               side_effect=manage.ManageError("nope")):
            self.assertEqual(manage.run_system_job("a" * 16), 1)
        self.assertEqual(manage.system_job("a" * 16)["error"], "nope")
        self.job_record(id="b" * 16, boot_id="another-boot")
        self.assertEqual(manage.system_job("b" * 16)["state"],
                         "interrupted")

    def test_restart_skips_legacy_stunnel(self):
        # Live 2026-12-13: restarting disabled stunnel4 beside our own
        # unit timed out after 5 min and its orphan held 445/777.
        present = {"ssh", "stunnel4", "vps-autoscript-stunnel"}
        with mock.patch.object(manage, "TEST_MODE", False), \
                mock.patch.object(manage, "unit_exists",
                                  side_effect=lambda u: u in present), \
                mock.patch.object(manage, "_unit_active",
                                  return_value=False, create=True), \
                mock.patch.object(manage, "system_run") as run:
            manage.restart_services()
        cmd = run.call_args[0][0]
        self.assertIn("vps-autoscript-stunnel", cmd)
        self.assertNotIn("stunnel4", cmd)

    def test_sync_mutation_refused_while_job_runs(self):
        self.job_record()
        with self.assertRaises(manage.ManageError):
            with manage.system_mutation_lock():
                pass

    def test_update_two_step_same_file_and_bot_restart(self):
        # A fake manifest and installer, never main: the update check
        # resolves a released version to its exact commit, verifies the
        # hash, and RUN installs that same file after a backup.
        def installer(version):
            return (f"#!/bin/bash\n# vps-autoscript\n"
                    f'SCRIPT_EDITION="vps-autoscript"\n'
                    f'SCRIPT_VERSION="{version}"\n').encode() \
                + b"# padding\n" * 200
        old, script = installer("1.0.0"), installer("1.1.0")
        pathlib.Path(manage.VERSION_FILE).write_text(json.dumps(
            {"edition": "vps-autoscript", "version": "1.0.0",
             "installer_sha256": hashlib.sha256(old).hexdigest(),
             "installed_at": "2026-01-01T00:00:00Z"}))
        self.addCleanup(lambda: pathlib.Path(
            manage.VERSION_FILE).unlink(missing_ok=True))
        manifest = {"edition": "vps-autoscript", "versions": [
            {"version": "1.0.0", "commit": "a" * 40,
             "installer_sha256": hashlib.sha256(old).hexdigest(),
             "released": "2026-01-01", "state_version": 2},
            {"version": "1.1.0", "commit": "b" * 40,
             "installer_sha256": hashlib.sha256(script).hexdigest(),
             "released": "2026-02-01", "state_version": 2}]}
        response = mock.MagicMock()
        response.read.return_value = script
        response.__enter__ = lambda s: s
        response.__exit__ = lambda *a: False
        with mock.patch.object(manage.urllib.request, "urlopen",
                               return_value=response) as urlopen:
            info = manage.download_release(
                "1.1.0", "update", manage.load_state(), manifest)
        self.assertIn("/" + "b" * 40 + "/install.sh",
                      urlopen.call_args[0][0])
        self.assertIn(manage.SYSTEM_JOBS_DIR, info["path"])
        with mock.patch.object(manage, "system_run") as run, \
                mock.patch.object(manage, "backup") as backup, \
                mock.patch.object(manage, "_unit_active", return_value=True):
            manage.run_update(manage.load_state(), info["sha256"])
        backup.assert_called_once()
        self.assertEqual(run.call_args_list[0][0][0][:2],
                         ["bash", info["path"]])
        self.assertTrue(run.call_args_list[0][1]["env"]
                        ["VPS_AUTOSCRIPT_RAW"].endswith("/" + "b" * 40))
        self.assertIn("vps-autoscript-telegram",
                      run.call_args_list[1][0][0])
        pathlib.Path(info["path"]).write_bytes(b"tampered")
        with self.assertRaises(manage.ManageError):
            manage.run_update(manage.load_state(), info["sha256"])

    def test_secret_tool_in_memory_only(self):
        record = manage.start_secret_tool(
            "cloudflare-dns", lambda: {"message": "done, no secret"})
        for _ in range(100):
            status = manage.secret_tool_status(record["id"])
            if status["state"] != "running":
                break
            time.sleep(0.01)
        self.assertEqual(status["log_tail"], "done, no secret")
        files = [p for p in pathlib.Path(manage.SYSTEM_JOBS_DIR).rglob("*")
                 if p.is_file()]
        self.assertEqual([p.name for p in files], [".lock"])


def buttons(screen):
    return [b for row in screen[1].get("inline_keyboard", []) for b in row]


class TelegramPanel(Base):
    def setUp(self):
        super().setUp()
        self.patches = fake_backends(manage)
        self.addCleanup(lambda: [p.stop() for p in self.patches])
        self.panel = telegram.Panel(mg=manage)

    def test_hub_is_grouped_and_pages_list_the_19(self):
        # The long 19-button hub is gone: four groups, and the pages
        # together are the terminal 19 in order, callbacks fitting.
        index = self.panel.system_tools_screen()
        self.assertEqual(len(buttons(index)), 5)
        tool_buttons = []
        for page in range(1, 5):
            screen = self.panel.system_group_screen(page)
            tool_buttons += [b for b in buttons(screen)
                             if b.get("callback_data", "").startswith("st|")
                             and not b["callback_data"].startswith(
                                 "st|group|")]
            for b in buttons(screen):
                self.assertLessEqual(
                    len(b.get("callback_data", "").encode()), 64)
        self.assertEqual([b["callback_data"][3:] for b in tool_buttons],
                         [t for t, _l, _h in EXPECTED])
        for number, (button, (_t, label, hint)) in enumerate(
                zip(tool_buttons, EXPECTED), 1):
            self.assertTrue(button["text"].startswith(f"{number}. {label}"))
            if hint:
                self.assertIn(hint, button["text"])

    def test_every_tool_screen_opens_on_shared_backend(self):
        for tid, _label, _hint in EXPECTED:
            screen = self.panel.system_tool_screen(tid)
            self.assertTrue(screen[0], tid)
            for b in buttons(screen):
                self.assertLessEqual(
                    len(b.get("callback_data", "").encode()), 64, tid)

    def test_confirm_cancel_and_one_time_token(self):
        screen = self.panel.system_tool_screen("restart-services")
        # Cancel and Back both land on the exact group (page 1 here).
        self.assertIn("st|group|1", [b.get("callback_data")
                                     for b in buttons(screen)])
        token = [b["callback_data"] for b in buttons(screen)
                 if b.get("callback_data", "").startswith("st|confirm|")][0]
        record = {"id": "c" * 16, "tool": "restart-services",
                  "label": "Restart services", "state": "running",
                  "elapsed": 0, "error": "", "log_tail": ""}
        with mock.patch.object(manage, "start_system_job",
                               return_value=record) as start, \
                mock.patch.object(manage, "system_job", return_value=record):
            self.panel.handle_callback(token)
            start.assert_called_once_with("restart-services", {},
                                          surface="telegram")
            with self.assertRaises(ValueError):
                self.panel.handle_callback(token)

    def test_change_domain_and_speed_limit_validation(self):
        flow = self.panel._system_flow("change-domain", "domain")
        screen, finished = self.panel._advance_system_flow(flow, "not a domain")
        self.assertFalse(finished)
        flow = self.panel._system_flow("speed-limit", "mbps")
        _screen, finished = self.panel._advance_system_flow(flow, "inf")
        self.assertFalse(finished)

    def test_typed_run_and_delete(self):
        flow = self.panel._system_flow("update-script", "run",
                                       {"sha256": "d" * 64})
        screen, finished = self.panel._advance_system_flow(flow, "run")
        self.assertIn("cancelled", screen[0])
        flow = self.panel._system_flow("uninstall", "delete")
        screen, _f = self.panel._advance_system_flow(flow, "delete")
        self.assertIn("cancelled", screen[0])
        with mock.patch.object(manage, "start_system_job",
                               return_value={"id": "e" * 16}) as start:
            flow = self.panel._system_flow("uninstall", "delete")
            screen, _f = self.panel._advance_system_flow(flow, "DELETE")
        start.assert_called_once()
        self.assertIn("no completion message", screen[0])

    def test_admin_only_and_secret_message_deleted_first(self):
        bot = telegram.Telegram("fake", panel=self.panel)
        calls = []
        bot.call = lambda method, payload=None, timeout=30: \
            calls.append(method) or {}
        bot.handle_update({"message": {"from": {"id": 9},
                                       "chat": {"id": 1},
                                       "text": "/menu"}}, {7})
        self.assertEqual(calls, [])
        flow = self.panel._system_flow("cloudflare-dns", "token",
                                       secret=True)
        bot.flows[(1, 7)] = flow
        with mock.patch.object(
                manage, "cloudflare_dns",
                return_value={"message": "updated"}) as cf:
            bot.handle_update({"message": {"from": {"id": 7},
                                           "chat": {"id": 1},
                                           "message_id": 5,
                                           "text": "SECRET-TOKEN"}}, {7})
            for _ in range(100):
                if cf.called:
                    break
                time.sleep(0.01)
        self.assertEqual(calls[0], "deleteMessage")
        self.assertEqual(cf.call_args[1]["token"], "SECRET-TOKEN")
        for path in pathlib.Path(manage.SYSTEM_JOBS_DIR).rglob("*"):
            if path.is_file():
                self.assertNotIn("SECRET-TOKEN", path.read_text(
                    errors="replace"))


def rows_of(screen):
    return [[b.get("callback_data") for b in row]
            for row in screen[1].get("inline_keyboard", [])]


class SharedGroupsAndHelpers(Base):
    def test_groups_cover_1_to_19_exactly_once_in_order(self):
        self.assertEqual(
            [(g["page"], g["title"], g["first"], g["last"])
             for g in manage.system_groups()], GROUPS)
        tools = [tool for g in manage.system_groups() for tool in g["tools"]]
        self.assertEqual([t[0] for t in tools], list(range(1, 20)))
        self.assertEqual([(t[1], t[2], t[3]) for t in tools], EXPECTED)
        self.assertEqual(len({t[1] for t in tools}), 19)

    def test_group_wrapping_and_exact_group_for_every_tool(self):
        self.assertEqual(manage.system_group(0)["page"], 4)
        self.assertEqual(manage.system_group(5)["page"], 1)
        for page, _title, first, last in GROUPS:
            for number in range(first, last + 1):
                self.assertEqual(
                    manage.system_group_for(
                        manage.SYSTEM_TOOLS[number - 1][0])["page"], page)

    def test_service_report_legacy_and_optional_are_not_failures(self):
        state = manage.load_state()
        with mock.patch.object(manage, "_service_states", return_value={
                "SSH-SSL": "green", "Xray": None, "nginx": "amber"}):
            report = manage.service_status_report(state)
        by_label = {e["label"]: e for e in report}
        # Our stunnel unit serving 445/777 is green even though the
        # disabled legacy stunnel4 exists; it is never its own failure.
        self.assertEqual(by_label["SSH-SSL"]["state"], "green")
        self.assertIn("stunnel4", by_label["SSH-SSL"]["any_of_units"])
        self.assertNotIn("stunnel4", by_label)
        self.assertEqual(by_label["Xray"]["state"], "unknown")
        self.assertEqual(by_label["DNSTT"]["state"], "off")
        self.assertTrue(by_label["DNSTT"]["optional"])

    def test_plain_cli_printers_stay_plain(self):
        import contextlib, io
        out = io.StringIO()
        with mock.patch.object(manage, "ports_status",
                               return_value=list(PORTS)), \
                contextlib.redirect_stdout(out):
            manage.ports_report()
        self.assertEqual(out.getvalue().splitlines()[0],
                         "tcp     443/8443                     HAProxy TLS  "
                         "[up]")
        out = io.StringIO()
        with mock.patch.object(manage, "bandwidth_status", return_value={
                "totals": None, "source": "vnstat", "detail": "A\n\nB",
                "interfaces": []}), contextlib.redirect_stdout(out):
            manage.bandwidth()
        self.assertEqual(out.getvalue(), "A\n\nB\n\n")  # byte for byte
        out = io.StringIO()
        with mock.patch.object(manage, "system_information",
                               return_value=dict(SYSTEM_INFO)), \
                contextlib.redirect_stdout(out):
            manage.system_info(manage.load_state())
        self.assertIn("domain:  example.com", out.getvalue())
        self.assertIn("TCP expected but NOT listening: 2053",
                      out.getvalue())
        self.assertNotIn("╭", out.getvalue())   # no box in the CLI


class TelegramGrouped(Base):
    def setUp(self):
        super().setUp()
        self.patches = fake_backends(manage)
        self.addCleanup(lambda: [p.stop() for p in self.patches])
        self.panel = telegram.Panel(mg=manage)

    def assert_fit(self, screen):
        self.assertLessEqual(len(screen[0]), 4000)
        for b in buttons(screen):
            self.assertLessEqual(
                len(b.get("callback_data", "").encode()), 64)

    def test_index_is_four_groups_and_main_menu_only(self):
        screen = self.panel.system_tools_screen()
        self.assertEqual(rows_of(screen),
                         [["st|group|1"], ["st|group|2"], ["st|group|3"],
                          ["st|group|4"], ["menu"]])
        for button, (page, title, first, last) in zip(
                buttons(screen), GROUPS):
            self.assertIn(f"{page}.", button["text"])
            self.assertIn(title, button["text"])
            self.assertIn(f"{first}–{last}", button["text"])
        self.assert_fit(screen)
        self.job_record()
        screen = self.panel.system_tools_screen()
        self.assertEqual(rows_of(screen)[4], ["st|job|" + "a" * 16])
        self.assertEqual(rows_of(screen)[5], ["menu"])

    def test_group_pages_exact_tools_and_aligned_navigation(self):
        for page, title, first, last in GROUPS:
            screen = self.panel.system_group_screen(page)
            self.assertIn(f"<b>{telegram.esc(title)}</b>", screen[0])
            self.assertIn(f"page {page}/4", screen[0])
            tool_rows = rows_of(screen)[:last - first + 1]
            self.assertEqual(
                [row[0] for row in tool_rows],
                [f"st|{EXPECTED[n - 1][0]}"
                 for n in range(first, last + 1)])
            for row, number in zip(tool_rows, range(first, last + 1)):
                self.assertEqual(len(row), 1)
            for button, number in zip(buttons(screen),
                                      range(first, last + 1)):
                _tid, label, hint = EXPECTED[number - 1]
                self.assertTrue(
                    button["text"].startswith(f"{number}. {label}"))
                if hint:
                    self.assertIn(hint, button["text"])
            previous = 4 if page == 1 else page - 1
            following = 1 if page == 4 else page + 1
            self.assertEqual(rows_of(screen)[-2],
                             [f"st|group|{previous}",
                              f"st|group|{following}"])   # wraps, no dead end
            self.assertEqual(rows_of(screen)[-1], ["system", "menu"])
            texts = [[b["text"] for b in row]
                     for row in screen[1]["inline_keyboard"]]
            self.assertIn("Previous", texts[-2][0])
            self.assertIn("Next", texts[-2][1])
            self.assertIn("Back", texts[-1][0])
            self.assertIn("Main menu", texts[-1][1])
            self.assert_fit(screen)

    def test_back_from_every_option_is_its_exact_group(self):
        for page, _title, first, last in GROUPS:
            for number in range(first, last + 1):
                tid = EXPECTED[number - 1][0]
                screen = self.panel.system_tool_screen(tid)
                self.assertEqual(rows_of(screen)[-1],
                                 [f"st|group|{page}", "menu"], tid)
                self.assert_fit(screen)

    def test_confirmations_flows_cancels_jobs_and_errors(self):
        # Detached-job confirmation: action, Cancel, then Back/Main.
        screen = self.panel.system_tool_screen("clear-logs")
        self.assertEqual(rows_of(screen)[-2], ["st|group|3"])
        self.assertEqual(rows_of(screen)[-1], ["st|group|3", "menu"])
        # Typed flows, including secrets.
        for tid, step, page in (("change-domain", "domain", 2),
                                ("cloudflare-dns", "token", 2),
                                ("speed-limit", "mbps", 3),
                                ("slowdns", "ns", 3),
                                ("uninstall", "delete", 4)):
            flow = self.panel._system_flow(tid, step)
            screen = self.panel._system_flow_screen(flow)
            self.assertEqual(rows_of(screen)[-1],
                             [f"st|group|{page}", "menu"], tid)
            self.assertEqual(rows_of(screen)[-2], [f"st|group|{page}"])
        # A group callback clears a flow: Cancel really cancels.
        _screen, flow, clear = self.panel.handle_callback("st|group|3")
        self.assertTrue(clear)
        self.assertIsNone(flow)
        # Inline confirmations.
        for data, page in (("st|speed-limit|clear", 3),
                           ("st|autokill-multi-login|disable", 3),
                           ("st|slowdns|setup", 3)):
            screen, _f, _c = self.panel.handle_callback(data)
            self.assertEqual(rows_of(screen)[-1],
                             [f"st|group|{page}", "menu"], data)
        # Typed cancellation lands on the exact page, not the index.
        flow = self.panel._system_flow("uninstall", "delete")
        screen, _done = self.panel._advance_system_flow(flow, "no")
        self.assertIn("page 4/4", screen[0])
        self.assertIn("cancelled", screen[0])
        # Job result: styled, log tail labelled, Back to its group.
        record = self.job_record(state="failed", error="boom <b>",
                                 finished=time.time())
        pathlib.Path(manage._system_job_paths(record["id"])[1]).write_text(
            "\n".join(f"log line {n} <x>" for n in range(200)))
        screen = self.panel.system_job_screen(record["id"])
        self.assertIn("<b>12. Clear cache</b>", screen[0])
        self.assertIn("⚠️ Error", screen[0])
        self.assertIn("boom &lt;b&gt;", screen[0])
        self.assertIn("Log tail", screen[0])
        self.assertEqual(screen[0].count("<pre>"),
                         screen[0].count("</pre>"))
        self.assertEqual(rows_of(screen)[-1], ["st|group|3", "menu"])
        self.assert_fit(screen)
        # Errors keep their context; a spent token does not invent one.
        self.assertEqual(self.panel.system_tool_for_callback(
            "st|clear-logs"), "clear-logs")
        self.assertIsNone(self.panel.system_tool_for_callback(
            "st|confirm|abc"))
        screen = self.panel.system_error_screen("no <b>way", "clear-logs")
        self.assertIn("no &lt;b&gt;way", screen[0])
        self.assertEqual(rows_of(screen), [["st|group|3", "menu"]])

    def test_uninstall_backup_first_keeps_group_4(self):
        screen = self.panel.system_tool_screen("uninstall")
        self.assertIn(["backup|uninstall"], rows_of(screen))
        self.assertEqual(rows_of(screen)[-1], ["st|group|4", "menu"])
        with mock.patch.object(manage, "auto_backup",
                               return_value="/root/backup.tgz") as backup:
            confirm, _f, _c = self.panel.handle_callback("backup|uninstall")
            backup.assert_not_called()   # first tap only confirms
            self.assertEqual(rows_of(confirm)[0], ["backup|uninstall-go"])
            self.assertEqual(rows_of(confirm)[-1], ["st|group|4", "menu"])
            done, _f, _c = self.panel.handle_callback("backup|uninstall-go")
            backup.assert_called_once()
            self.assertIn("/root/backup.tgz", done[0])
            self.assertEqual(rows_of(done), [["st|group|4", "menu"]])
        # The main menu's own Backup is unchanged.
        self.assertEqual(rows_of(self.panel.backup_screen()),
                         [["backup|go"], ["menu"]])

    def test_old_callbacks_do_not_crash(self):
        for data in ("system", "st|ports", "st|service-status", "ports",
                     "quic", "speedtest", "speedtest|history|0",
                     "st|group|junk", "st|group|99", "st|group"):
            screen, _flow, _clear = self.panel.handle_callback(data)
            self.assertTrue(screen[0], data)
            self.assert_fit(screen)

    def test_styled_service_ports_system_bandwidth(self):
        with mock.patch.object(manage, "service_status_report",
                               return_value=list(SERVICE_REPORT)):
            screen = self.panel.service_status_screen()
        text = screen[0]
        self.assertNotIn("<pre>", text)
        self.assertIn("🟢 <b>2</b> healthy", text)
        self.assertIn("🔴 <b>1</b> down", text)
        self.assertLess(text.index("Needs attention"), text.index("Active"))
        self.assertIn("SSH-SSL", text.split("Active")[1])  # not a failure
        self.assertIn("⚪ DNSTT — not enabled; optional", text)
        self.assertIn("<code>nginx · tcp 2053", text)

        text = self.panel.ports_table_screen()[0]
        self.assertNotIn("<pre>", text)
        self.assertIn("🟢 <b>1</b> up", text)
        self.assertLess(text.index("Needs attention"), text.index("🟢 Up"))
        self.assertIn("<code>tcp 127.0.0.1:7100/7200/7300</code>", text)
        self.assertIn("Off / not checked", text)

        text = self.panel.system_info_screen()[0]
        self.assertNotIn("<pre>", text)
        for piece in ("<b>🖥 Server</b>", "<code>example.com</code>",
                      "VPS-AUTOSCRIPT [ v1.0.0 ] · vps-autoscript",
                      "Ubuntu 24.04.5 LTS",
                      "<b>CPU:</b> AMD EPYC ×2", "<b>🧠 Resources</b>",
                      "<b>👥 Accounts</b>", "<b>🌐 Network</b>",
                      "TCP expected but not listening"):
            self.assertIn(piece, text)

        text = self.panel.bandwidth_screen()[0]
        self.assertNotIn("<pre>", text)
        self.assertLess(text.index("Today"), text.index("vnstat detail"))
        self.assertIn("Month", text)
        self.assertIn("truncated", text)

    def test_styled_empty_error_and_escaping(self):
        with mock.patch.object(manage, "service_status_report",
                               return_value=[]):
            self.assertIn("No services",
                          self.panel.service_status_screen()[0])
        self.assertIn("No ports", self.panel.ports_table_screen([])[0])
        empty = {"totals": None, "source": "empty", "detail": "",
                 "interfaces": []}
        self.assertIn("no data yet", self.panel.bandwidth_screen(empty)[0])
        counters = {"totals": None, "source": "counters", "detail": "",
                    "interfaces": [{"name": "eth0", "received": 1024,
                                    "sent": 2048}]}
        self.assertIn("since boot",
                      self.panel.bandwidth_screen(counters)[0])
        evil = [dict(SERVICE_REPORT[2], label="<script>x</script>")]
        with mock.patch.object(manage, "service_status_report",
                               return_value=evil):
            text = self.panel.service_status_screen()[0]
        self.assertIn("&lt;script&gt;", text)
        self.assertNotIn("<script>", text)
        info = dict(SYSTEM_INFO, domain="<b>example.com</b>")
        text = self.panel.system_info_screen(info=info)[0]
        self.assertIn("&lt;b&gt;example.com", text)
        # Unknown (not checked) is said, not dressed as down.
        report = [dict(SERVICE_REPORT[0], state="unknown",
                       detail="not checked (no systemctl, or test mode)")]
        with mock.patch.object(manage, "service_status_report",
                               return_value=report):
            text = self.panel.service_status_screen()[0]
        self.assertIn("Not checked", text)
        self.assertIn("🔴 <b>0</b> down", text)


class TerminalGrouped(Base):
    def setUp(self):
        super().setUp()
        self.state = manage.load_state()
        patches = [
            mock.patch.object(manage, "server_ipv4",
                              return_value="192.0.2.1"),
            mock.patch.object(manage, "_service_states",
                              return_value={"Xray": "green"}),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_menu(self, answers, width=80):
        import contextlib, io
        out = io.StringIO()
        with mock.patch.object(manage, "_term_width", return_value=width), \
                mock.patch("builtins.input",
                           side_effect=list(answers)) as asked, \
                contextlib.redirect_stdout(out):
            manage._system_menu(self.state)
        return out.getvalue(), asked

    def test_index_and_pages_render_wide_and_narrow(self):
        for width in (80, 40):
            index = manage._system_index_box(width)
            self.assertTrue(all(manage._vlen(line) == width
                                for line in index), width)
            text = "\n".join(index)
            for _page, title, _f, _l in GROUPS:
                self.assertIn(title, text)
            self.assertNotIn("Service status", text)  # short index
            for page, title, first, last in GROUPS:
                lines = manage._system_group_box(
                    manage.system_group(page), width)
                self.assertTrue(all(manage._vlen(line) == width
                                    for line in lines), (width, page))
                text = "\n".join(lines)
                self.assertIn(f"{title.upper()} · {page}/4", text)
                for number in range(first, last + 1):
                    self.assertIn(EXPECTED[number - 1][1], text)
                others = [n for n in range(1, 20)
                          if not first <= n <= last]
                for number in others:
                    self.assertNotIn(f" {number}  {EXPECTED[number-1][1]}",
                                     text)
                for word in ("P  Previous", "N  Next", "0  Back",
                             "M  Main menu"):
                    self.assertIn(word, text)

    def test_navigation_keys_wrap_back_and_main(self):
        # 1 → P wraps to 4 → N wraps to 1 → n to 2 → 0 index → m main.
        text, _ = self.run_menu(["1", "P", "N", "n", "0", "m"])
        self.assertEqual(text.count("SCRIPT & DANGER · 4/4"), 1)
        self.assertEqual(text.count("STATUS & PERFORMANCE · 1/4"), 2)
        self.assertEqual(text.count("DOMAIN & TLS · 2/4"), 1)
        self.assertEqual(text.count("19 options"), 2)   # index twice
        # Lowercase p, then M straight from a page: no index again.
        text, _ = self.run_menu(["2", "p", "M"])
        self.assertEqual(text.count("19 options"), 1)
        self.assertIn("STATUS & PERFORMANCE · 1/4", text)

    def test_invalid_choices_are_reasked_not_obeyed(self):
        text, asked = self.run_menu(
            ["9", "x", "2", "3", "99", "j", "0", "0"])
        # 3 is a real option but not on page 2, so it never ran.
        self.assertIn("is not on this menu", text)
        self.assertNotIn("3 · PORTS", text)
        self.assertEqual(asked.call_count, 8)

    def test_result_back_is_exact_page_and_m_is_main(self):
        with mock.patch.object(manage, "service_status_report",
                               return_value=list(SERVICE_REPORT)):
            text, _ = self.run_menu(["1", "1", "", "0", "0"])
            self.assertIn("1 · SERVICE STATUS", text)
            self.assertEqual(text.count("STATUS & PERFORMANCE · 1/4"), 2)
            text, _ = self.run_menu(["1", "1", "m"])
            self.assertEqual(text.count("STATUS & PERFORMANCE · 1/4"), 1)
            self.assertEqual(text.count("19 options"), 1)
            # An invalid pause answer is re-asked.
            text, _ = self.run_menu(["1", "1", "zzz", "0", "0", "0"])
            self.assertIn("is not a choice", text)

    def test_eof_and_ctrl_c_are_safe(self):
        import contextlib, io
        with mock.patch("builtins.input", side_effect=EOFError), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(EOFError):   # interactive() catches it
                manage._system_menu(self.state)
        text, _ = self.run_menu([KeyboardInterrupt()])
        self.assertIn("19 options", text)       # Ctrl-C at index: main
        text, _ = self.run_menu(["3", KeyboardInterrupt(), "0"])
        self.assertEqual(text.count("19 options"), 2)  # page → index

    def test_latest_job_only_when_one_exists(self):
        text, _ = self.run_menu(["j", "0"])     # j invalid without a job
        self.assertIn("is not on this menu", text)
        record = self.job_record(state="done", finished=time.time())
        pathlib.Path(manage._system_job_paths(record["id"])[1]).write_text(
            "apt cache cleaned\n")
        text, _ = self.run_menu(["j", "", "0"])
        self.assertIn("Job status / result", text)
        self.assertIn("JOB STATUS / RESULT", text)
        self.assertIn("apt cache cleaned", text)
        self.assertEqual(text.count("19 options"), 2)  # Back to index

    def test_styled_boxes_wide_and_narrow(self):
        for width in (80, 40):
            boxes = [
                manage._service_status_box(self.state, width,
                                           list(SERVICE_REPORT)),
                manage._ports_box(width, list(PORTS)),
                manage._system_info_box(self.state, width,
                                        dict(SYSTEM_INFO)),
                manage._bandwidth_box(width, dict(BANDWIDTH)),
            ]
            for lines in boxes:
                self.assertTrue(all(manage._vlen(line) == width
                                    for line in lines), width)
            service, ports, info, bandwidth = (
                "\n".join(box) for box in boxes)
            self.assertLess(service.index("NEEDS ATTENTION"),
                            service.index("ACTIVE"))
            self.assertIn("2 healthy", service)
            self.assertIn("DNSTT", service)
            self.assertIn("1 up", ports)
            self.assertIn("not listening", ports)
            for piece in ("SERVER", "RESOURCES", "ACCOUNTS", "NETWORK",
                          "example.com", "AMD EPYC", "v1.0.0"):
                self.assertIn(piece, info)
            self.assertLess(bandwidth.index("Today"),
                            bandwidth.index("VNSTAT DETAIL"))
        self.assertIn("No services", "\n".join(
            manage._service_status_box(self.state, 40, [])))
        self.assertIn("No ports", "\n".join(manage._ports_box(40, [])))
        self.assertIn("no data yet", "\n".join(manage._bandwidth_box(
            40, {"totals": None, "source": "empty", "detail": "",
                 "interfaces": []})))

    def test_update_menu_back_and_main(self):
        import contextlib, io
        for answers, expected in ((["0"], "back"), (["m"], "main")):
            with mock.patch("builtins.input", side_effect=answers), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(manage._update_menu(self.state), expected)
            self.assertIn("18 · UPDATE SCRIPT", out.getvalue())
            self.assertIn("M  Main menu", out.getvalue())


if __name__ == "__main__":
    unittest.main()
