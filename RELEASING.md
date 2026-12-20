# Releasing a version

How **vps-autoscript** versions are numbered and cut. The same rules apply
in every edition; each edition versions independently, in its own repo,
with its own `versions.json`.

The `hardening` branch uses the separate `vps-autoscript-hardening`
edition and reads its own manifest. Do not copy upstream release entries:
doing so would let an update or rollback reinstall the unhardened code.
Leave the manifest empty until the fork has a staging-tested release.

## Numbering

`X.Y.Z`, stored without the `v` (people may type `v1.0.0`; files never do).

- **Patch** (`1.0.1`) — bug fixes only.
- **Minor** (`1.1.0`) — a feature, or support for a new OS release.
- **Major** (`2.0.0`) — something breaking: ports, paths, state or
  behaviour an operator or client depends on.
- README-only or test-only changes get **no bump** and no release.

`SCRIPT_VERSION` in `install.sh` is the only place the version lives.
`manage.py` reads the marker a verified install wrote
(`/etc/vps-autoscript/version.json`), never a copy of the number.

## Cutting a release

1. Bump `SCRIPT_VERSION` in `install.sh`, add the version to
   `CHANGELOG.md`, and refresh the component pins in `install.sh` if any
   component changed.
2. Test it: the local tests, and a real install on a real box where the
   change warrants one. Judge the install by its verification section.
3. Push the **code commit** to the edition's branch (`hardening` for this
   fork). Note its exact 40-hex commit.
4. In a separate **manifest commit**, add the release to `versions.json`:

   ```json
   {
     "version": "1.0.0",
     "commit": "<the code commit, 40 hex>",
     "installer_sha256": "<sha256 of install.sh at that commit>",
     "released": "YYYY-MM-DD",
     "state_version": 2
   }
   ```

   Hash the file as it is at the code commit, not the working copy:
   `git show <commit>:install.sh | sha256sum`. `state_version` is the
   state format that release understands (2 today; bump it only when the
   state format really changes, knowing older releases will then be
   refused as rollbacks from a newer state).
5. Optionally tag the code commit `vX.Y.Z`. The manifest is what clients
   trust; the tag is for people.

The manifest commit is separate on purpose: the manifest must name a
commit that already exists, and a commit cannot contain its own hash.
Until step 4 lands, the code is on the branch but **not released** — update
checks will not offer it. That is also why `versions.json` starts empty:
v1.0.0's code commit does not exist until it is pushed.

## Never

- Never reuse a version number, move a tag, or edit a released entry's
  commit or hash. A bad release is fixed by the next patch, not by
  rewriting history — clients have already verified the old hash.
- Never put a URL, branch or tag in the manifest. Clients resolve the
  exact commit themselves and refuse anything that does not match the
  hash, edition and `SCRIPT_VERSION`.
