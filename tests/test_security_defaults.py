"""Privileged actions are mocked; these tests never modify system users."""

import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("manage_security", ROOT / "manage.py")
manage = importlib.util.module_from_spec(spec)
with mock.patch.dict(os.environ, {"VPS_AUTOSCRIPT_TEST": "1"}):
    spec.loader.exec_module(manage)


def state(*names):
    return {"domain": "example.com", "ssh": [
        {"name": name, "expiry": "2099-01-01"} for name in names]}


class Restore(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.local = root / "state.json"
        self.snapshot = root / "backup.json"
        self.token = root / "download-token"
        self.token.write_text("destination-token\n")
        system_run = self.patch("system_run")
        self.patch("STATE_PATH", str(self.local))
        self.patch("DOWNLOAD_TOKEN_PATH", str(self.token))
        self.patch("render_xray")
        self.patch("render_hysteria")
        self.commands = system_run

    def patch(self, name, *value):
        patcher = mock.patch.object(manage, name, *value)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def write_backup(self, data, **fields):
        self.snapshot.write_text(json.dumps({
            "format": "vps-autoscript-backup", "state": data, **fields}))

    def test_existing_unmanaged_os_account_is_never_changed(self):
        self.write_backup(state("localuser"))
        user = SimpleNamespace(pw_uid=1001, pw_shell="/bin/bash")
        with mock.patch.object(manage, "TEST_MODE", False), \
                mock.patch.object(manage.pwd, "getpwnam", return_value=user):
            with self.assertRaisesRegex(manage.ManageError, "not a managed"):
                manage.restore(self.snapshot)
        self.commands.assert_not_called()
        self.assertFalse(self.local.exists())

    def test_invalid_shadow_value_fails_before_any_mutation(self):
        self.write_backup(state("vpnuser"), ssh_password_hashes={
            "vpnuser": "not a valid stored hash"})
        with self.assertRaisesRegex(manage.ManageError, "invalid SSH password"):
            manage.restore(self.snapshot)
        self.commands.assert_not_called()
        self.assertFalse(self.local.exists())

    def test_omitted_ssh_account_requires_explicit_reconciliation(self):
        self.local.write_text(json.dumps(state("vpnuser")))
        self.write_backup(state())
        with self.assertRaisesRegex(manage.ManageError, "omits locally managed"):
            manage.restore(self.snapshot)
        self.commands.assert_not_called()

    def test_restore_locks_passwordless_account_and_keeps_local_settings(self):
        self.local.write_text(json.dumps(
            dict(state("vpnuser"), rclone_remote="local-crypt:backups")))
        self.write_backup(dict(state("vpnuser"), rclone_remote="other:backups"),
                          download_token="snapshot-token")
        with mock.patch.object(manage, "_restore_existing_users",
                               return_value={"vpnuser"}):
            restored = manage.restore(self.snapshot)
        self.commands.assert_any_call(["usermod", "-L", "vpnuser"])
        self.assertTrue(restored["ssh"][0]["disabled"])
        self.assertEqual(restored["rclone_remote"], "local-crypt:backups")
        self.assertEqual(self.token.read_text(), "destination-token\n")


class Credentials(unittest.TestCase):
    def test_xray_config_is_readable_only_by_root_and_service_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp, "config.json")
            with mock.patch.object(manage, "XRAY_CONFIG", str(config)), \
                    mock.patch.object(manage, "XRAY_BIN", f"{tmp}/absent"), \
                    mock.patch.object(manage, "_ensure_log_dir"), \
                    mock.patch.object(manage, "TEST_MODE", False), \
                    mock.patch.object(manage.grp, "getgrnam",
                                      return_value=SimpleNamespace(gr_gid=1234)), \
                    mock.patch.object(manage.os, "chown") as chown:
                manage.render_xray(manage.migrate_state(state()), restart=False)
            self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)
            self.assertEqual(chown.call_args[0][1:], (0, 1234))

    def test_openvpn_accepts_only_active_managed_users(self):
        fixture = state("vpnuser")
        self.assertEqual(manage.openvpn_client_connect(
            fixture, {"username": "localuser"}), 1)
        self.assertEqual(manage.openvpn_client_connect(
            fixture, {"username": "vpnuser"}), 0)
        fixture["ssh"][0]["disabled"] = True
        self.assertEqual(manage.openvpn_client_connect(
            fixture, {"username": "vpnuser"}), 1)

    def test_remote_upload_requires_rclone_crypt(self):
        command = ["rclone", "listremotes", "--long"]
        result = subprocess.CompletedProcess(command, 0,
                                             "cloud: drive\nsafe: crypt\n", "")
        with mock.patch.object(manage, "system_run", return_value=result) as run:
            with self.assertRaisesRegex(manage.ManageError, "crypt remote"):
                manage._rclone_copy({"rclone_remote": "cloud:backups"},
                                    "backup.json", required=True)
            self.assertEqual(run.call_count, 1)
            manage._rclone_copy({"rclone_remote": "safe:backups"},
                                "backup.json", required=True)
            run.assert_called_with(["rclone", "copy", "backup.json", "safe:backups"],
                                   check=False)
