# Pitik 1.1.0 hardware qualification (owner)

This branch is a local 1.1.0-dev candidate, not a release. Browser fakes and Renode do not test Hotone's updater,
real flash timing, USB permissions or audio on silicon. Keep the official V2.2 file and your backups.

1. Make the runtime file from the local page using the official V2.2 ZIP or BIN. Confirm SHA-256
   `8cff7d12b52a7762c59d061eced30514c4b33168eae32c93bf26719d2d20d010`.
2. Back up presets in the Ampero Editor; keep original user IR and Sound Clone files.
3. Power off, hold FS1, power on (update mode), then install the page-made file from the Ampero Editor.
   Check GLOBAL > About: `V2.2 + Pitik 1.1.0-dev 89b3d8f3`. The editor must still report V2.2.
4. Close the editor. Open the local page in Chrome or Edge, allow MIDI/system exclusive, and connect/read.
   Expect stock teal with no saved record, or the value saved by UI patch 0.4. Set off, stock, then white;
   each must change live. Re-read, unplug/reconnect USB, then power-cycle and read again. The last saved value
   must remain. A timeout on stock/1.0.0 must leave the colour buttons disabled.
5. Tour FS1/FS2 preset, CTRL, tap tempo and looper/drum-slot colours. Only teal changes; green/red/blue and blink
   behaviour stay stock. Check audio during a SET, then normal playback, presets and USB audio.
6. Click **Disconnect** on the page and confirm it reports disconnected; verify the editor can open the port without closing the tab. If port release is not confirmed, close the tab. With the editor: read/backup presets, select and save a
   backed-up user preset, upload a known user IR, and verify both readback and sound. Keep every file needed to undo
   these writes. This deliberately checks stock request dispatch with the new hook present.
7. Qualify restore through FS1 update mode (power off, hold FS1, power on): install stock V2.2, check boot and editor,
   then reinstall the candidate through the same route. Confirm the saved LED setting returns. Do not attempt an
   install from the running application. Optional factory reset testing requires backups: it wipes presets, IRs and
   clones but should retain the LED setting.

Record the browser/OS, input/output hashes, About string and each result. A failed/stalled install needs a capture
and stock recovery through FS1 update mode. Only after owner approval: final version/hash rebuild, all gates,
CHANGELOG date, tag, push/deploy and announcement. None of these publishing steps is part of this branch.
