# Pitik 1.1.0 hardware qualification (owner)

This branch prepares 1.1.0 for manual publication on 2026-10-31. Browser fakes and Renode do not test Hotone's updater,
real flash timing, USB permissions or audio on silicon. Keep the official V2.2 file and your backups.

1. Make the runtime file from the local page using the official V2.2 ZIP or BIN. Confirm SHA-256
   `20bf1f0795e96641d661390054964bd6fe991fcae9e3705582b525e99bdd09a5`.
2. Back up presets in the Ampero Editor; keep original user IR and Sound Clone files.
3. Power off, hold FS1, power on (update mode), then install the page-made file from the Ampero Editor.
   Check GLOBAL > About: `V2.2 + Pitik 1.1.0 3b91a1bc`. If the editor displays a firmware version, it must remain V2.2; the owner’s editor showed no version.
4. Close the editor. Open the local page in Chrome or Edge, allow MIDI/system exclusive, and connect/read.
   Expect stock teal with no saved record, or the value saved by UI patch 0.4. Set off, stock, then white;
   each must change live. Re-read, unplug/reconnect USB, then power-cycle and read again. The last saved value
   must remain. A timeout on stock/1.0.0 must leave the colour buttons disabled.
5. Tour FS1/FS2 preset, CTRL, tap tempo and looper/drum-slot colours. Only teal changes; green/red/blue and blink
   behaviour stay stock. Check audio during a SET, then normal playback, presets and USB audio.
6. Click **Disconnect & refresh** and confirm the page reloads with live controls disabled. Verify another MIDI app can open the port while the refreshed tab stays open. If it is still busy, close other MIDI tabs. With the editor: read/backup presets, select and save a
   backed-up user preset, upload a known user IR, and verify both readback and sound. Keep every file needed to undo
   these writes. This deliberately checks stock request dispatch with the new hook present.
7. Qualify restore through FS1 update mode (power off, hold FS1, power on): install stock V2.2, check boot and editor,
   then reinstall the candidate through the same route. Confirm the saved LED setting returns. Do not attempt an
   install from the running application. Optional factory reset testing requires backups: it wipes presets, IRs and
   clones but should retain the LED setting.

Record the browser/OS, input/output hashes, About string and each result. A failed/stalled install needs a capture
and stock recovery through FS1 update mode. Only after owner approval: final version/hash rebuild, all gates,
tag, push/deploy and announcement. Publication is manual; the reminder does not publish anything.

## Owner evidence — 2026-10-19

Tested development identity: `V2.2 + Pitik 1.1.0-dev 89b3d8f3`, SHA-256 `8cff7d12b52a7762c59d061eced30514c4b33168eae32c93bf26719d2d20d010`.
Vivaldi 8.2.4133.76 on Linux; two preset backups saved on macOS. Owner reports live controls and colour/audio tour passed;
known white remained after power-cycle and page readback selected white. Editor read presets and unchanged preset save,
switch-away/back, settings/readback/sound passed without errors. A prepared mono 24-bit 44.1 kHz 1024-sample IR imported
through the editor produced sound. Stock reinstall, stock editor read/backup, candidate reinstall and known-colour
persistence passed. Editor version was not displayed.

Disconnect was tested separately on the updated page: raw MIDI open was busy while connected, remained busy after
Disconnect, and succeeded after closing the tab. A follow-up read-only test in Chrome 153 proved a same-tab reload releases raw MIDI. The updated Disconnect & refresh button itself passed that same real-Mini/raw-port check in Chrome 153; owner Vivaldi confirmation remains.
This is not evidence that a Web MIDI close resolves OS ownership on every platform.

Final identity `V2.2 + Pitik 1.1.0 3b91a1bc` removes the development suffix; firmware C sources are unchanged.
Final build/browser/emulator checks are recorded with the release preparation. The exact final image still needs an
owner boot/About/settings smoke check before publication. No Windows MIDI test or automated updater is included.

## Final-build checks — 2026-10-19

- Private/public source identity and all three patch outputs agree; official BIN/ZIP page/CLI outputs match, wrong inputs rejected, no vendor bytes shipped by the recipe checks.
- Updated settings browser suite passes, including explicit port-close calls, reconnect/no additional MIDI on Disconnect, busy guards, close rejection recovery and page reload on successful Disconnect, with close-tab recovery if cleanup fails.
- Final image Renode UI/LED tours and five settings boots pass: live white/off, reboot persistence, newest bad CRC falls back to older white, both bad CRCs fall back to stock. Own flash writes stay in the two settings sectors.
- Final page-generated output matches the SHA-256 above. Responsive light/dark layouts, keyboard shortcuts/radio navigation and forced-colours captures checked.
- The exact final image has not yet been installed on the owner’s unit. Final boot/About/settings smoke remains before publication.
