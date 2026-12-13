"""System & Tools alignment tests: fake state, mocked subprocess/systemd.

Nothing here restarts, updates, uninstalls, touches TLS or talks to a
network. The one real child process is `python3 -c print(...)`, to prove
a detached job's log captures child output as well as manage.py's own.
"""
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
        mock.patch.object(mg, "service_status", printer("xray active")),
        mock.patch.object(mg, "ports_report",
                          printer("tcp 443 HAProxy  [up]")),
        mock.patch.object(mg, "system_info", printer("domain: example.com")),
        mock.patch.object(mg, "bandwidth", printer("vnstat table")),
        mock.patch.object(mg, "_vnstat_totals", return_value=None),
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
        self.assertIn("for tid, label, hint, _kind in SYSTEM_TOOLS", source)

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
        script = b"#!/bin/bash\n# unified-vps-panel vps-autoscript\n" \
            + b"# padding\n" * 200
        response = mock.MagicMock()
        response.read.return_value = script
        response.__enter__ = lambda s: s
        response.__exit__ = lambda *a: False
        with mock.patch.object(manage.urllib.request, "urlopen",
                               return_value=response):
            info = manage.download_update()
        self.assertIn(manage.SYSTEM_JOBS_DIR, info["path"])
        with mock.patch.object(manage, "system_run") as run, \
                mock.patch.object(manage, "_unit_active", return_value=True):
            manage.run_update(manage.load_state(), info["sha256"])
        self.assertEqual(run.call_args_list[0][0][0][:2],
                         ["bash", info["path"]])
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

    def test_hub_lists_19_in_order_callbacks_fit(self):
        screen = self.panel.system_tools_screen()
        tool_buttons = [b for b in buttons(screen)
                        if b.get("callback_data", "").startswith("st|")]
        self.assertEqual([b["callback_data"][3:] for b in tool_buttons],
                         [t for t, _l, _h in EXPECTED])
        for number, (button, (_t, label, hint)) in enumerate(
                zip(tool_buttons, EXPECTED), 1):
            self.assertTrue(button["text"].startswith(f"{number}. {label}"))
            if hint:
                self.assertIn(hint, button["text"])
        for b in buttons(screen):
            self.assertLessEqual(len(b.get("callback_data", "").encode()), 64)

    def test_every_tool_screen_opens_on_shared_backend(self):
        for tid, _label, _hint in EXPECTED:
            screen = self.panel.system_tool_screen(tid)
            self.assertTrue(screen[0], tid)
            for b in buttons(screen):
                self.assertLessEqual(
                    len(b.get("callback_data", "").encode()), 64, tid)

    def test_confirm_cancel_and_one_time_token(self):
        screen = self.panel.system_tool_screen("restart-services")
        self.assertIn("system", [b.get("callback_data")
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


if __name__ == "__main__":
    unittest.main()
