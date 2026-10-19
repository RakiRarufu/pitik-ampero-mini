# Pitik 1.1.0 — manual publication

Planned publication: **2026-10-31, 19:00 Asia/Manila** (two weeks after 1.0.0).
Local desktop reminder only; no automatic push, tag, GitHub release or deployment.
The reminder runs on the owner's Linux machine; if it is off, its persistent timer catches up when the user session starts.

## Before publication

- Read TESTING.md. Development candidate hardware checks passed; complete the exact final-image boot/About/settings smoke check.
- Final runtime About: `V2.2 + Pitik 1.1.0 3b91a1bc`.
- Final runtime output SHA-256: `20bf1f0795e96641d661390054964bd6fe991fcae9e3705582b525e99bdd09a5`.
- Never attach stock/patched firmware, IRs, per-unit licence captures or vendor assets to the release.
- Use Disconnect & refresh before another MIDI app. MIDIPort.close alone did not free raw ALSA; same-tab reload did in Chrome 153. If still busy, close other MIDI tabs.
- Change README's “Prepared release” line and CHANGELOG's “prepared for manual publication” heading to released, using the actual date if it changes.
- Run the README maintainer checks after any further changes. Check the prepared branch has no unrelated next-feature work.

## Publish from the local public clone

Review before running: **pushing main updates the connected Cloudflare site**.
Commit the release-date/status edits on `prepare/pitik-1.1.0` before these commands.
If remote main has advanced, reconcile it and rerun relevant checks before proceeding.

```sh
git fetch origin
git switch main
git merge --ff-only origin/main
git merge --ff-only prepare/pitik-1.1.0
git tag -a v1.1.0 -m 'Pitik 1.1.0'
git push origin main v1.1.0
gh release create v1.1.0 --verify-tag --title 'Pitik 1.1.0' --notes-file RELEASE_NOTES.md
```

After deployment, verify the live page builds the expected hash and live GET/SET works. Check old fixed off/white outputs
still match README. Downloaded source must work offline. The site must not serve `.git`, build tools or firmware files.
Community announcement is separate and manual; planned next audience is Guitar Multi-Effects/Stomps And Pedals.

## Reminder management (local Linux)

```sh
systemctl --user list-timers pitik-110-release-reminder.timer
systemctl --user disable --now pitik-110-release-reminder.timer
```

The second command cancels the reminder. Units live in `~/.config/systemd/user/`; the service only calls notify-send.
