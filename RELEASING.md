# Pitik 1.1.0 release record

Released 2026-11-28. This is the **live footswitch LED settings** release only; it does not include the later tuner or
HOLD work.

- Runtime About identity: `V2.2 + Pitik 1.1.0 3b91a1bc`
- Runtime output SHA-256: `20bf1f0795e96641d661390054964bd6fe991fcae9e3705582b525e99bdd09a5`
- Existing 1.0.0 off/white outputs are unchanged (see README).
- No firmware, vendor assets, patched images or per-unit licence data are attached to the GitHub release.
- Pushing `main` updates the connected Cloudflare static site. The public page supports Web MIDI GET/SET for stock teal,
  off and white; it reads the current value before enabling changes and reports failures.
- Community announcements are separate and were not made as part of this release.

The recorded release gate passed for source identity, generated patch outputs, BIN/ZIP and browser/CLI parity, invalid
input refusal, and fake-MIDI settings cases. Owner hardware evidence for the live settings and persistence is in
TESTING.md. The owner reports the feature has been tested repeatedly on the Mini; the detailed archived test record is
for the development identity. The final identity was not separately installed and checked in this session.
