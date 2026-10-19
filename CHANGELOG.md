# Changelog

Versions follow [Semantic Versioning](https://semver.org/): MAJOR = needs another Hotone firmware version or breaks
settings, MINOR = a new feature or option, PATCH = a fix. Builds that are not released carry `-dev`.

## 1.1.0 (2026-10-31, prepared for manual publication)
- Live teal stock/off/white over Web MIDI, saved on the Mini; requires the runtime firmware build.
- Connect reads the current setting; busy, timeout and disconnect states prevent unconfirmed changes.
- Existing 1.0.0 fixed-colour downloads and hashes remain available; live-colour firmware is the default.
- Install/live-settings shortcuts, completed-install power-cycle guidance, explicit MIDI Disconnect & refresh and clearer keyboard focus.
- Development candidate tested on the owner’s V2.2 Mini: live settings/power-cycle persistence, editor preset save/readback/playback and IR upload/playback.
- Disconnect & refresh reloads the page to release MIDI; it clears the page’s file/download selection but leaves saved Mini settings unchanged.

## 1.0.0 (2026-10-17)
- Footswitch teal light (preset mode, and the looper's drum-machine slot while the drums play) off or white, chosen
  when the file is made.
- GLOBAL > About shows `V2.2 + Pitik 1.0.0 <build hash>` (off `08dd891c`, white `4f2770aa`). The Ampero Editor still
  sees V2.2.
- Browser page (runs locally, no network) and command line (`node patcher.js`), same code and same output.
- Input: Hotone's zip as downloaded, or the `Ampero Mini_firmware_V2.2.bin` inside it (sha256 `2928e3ca...6f7c`, the
  gate for both). For Hotone firmware V2.2 only.
- Output sha256: off `d78cfe47c8acf35ff7e15a3e56b844ae1ebfe4cd8d42d43f112a0438ebf3fae6`, white
  `60bd65ac01a432b2c2d1777d840aae28f26c03d82ad7c33ed24b2d4e37022bf2` (clang 22.1.8).
