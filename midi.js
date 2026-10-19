// Pitik 1.1.0: Web MIDI client for the UI patch 0.4 settings protocol. Plain classic script (globals; loads from file://), no dependencies,
// no network. Every byte below is traced to scripts/patch_ui_settings.c ("C") or a doc line, cited next to it.

// Frame header F0 21 25 7F "MP-2": docs/status/settings-storage.md:129, editor.md:56-59 (the firmware accepts any
// bytes 3-7; the Mini's own are 7F "MP-2"), going-public.md:183 (stock request sent from a page on the unit).
const HDR = [0xF0, 0x21, 0x25, 0x7F, 0x4D, 0x50, 0x2D, 0x32];
const KIND_REQUEST = 0x11;   // byte 8 of a request (bootloader.md:157, editor.md:56)
const KIND_REPLY = 0x12;     // byte 8 of a reply (diagnostic-patch.md:24, settings-storage.md:131)
// Request ids are bytes 9..12, big endian (C:113): 0x27900 SET and 0x27A00 GET (C:21-22), i.e. 00 02 79 00 and
// 00 02 7A 00 (settings-storage.md:129-130; amidi example ui-patch.md:590-592).
const ID_SET = [0x00, 0x02, 0x79, 0x00];
const ID_GET = [0x00, 0x02, 0x7A, 0x00];
const CMD_SET = ID_SET[2], CMD_GET = ID_GET[2];
const REPLY_FIXED = 13;      // F0 + 7 header bytes + kind + 4 id bytes = bytes 0..12, then the payload (C:6-7)
const PORT_NAME = /ampero\s*mini/i;   // the port is "Ampero Mini MIDI 1" (going-public.md:182)

// Settings, index = key (C:24-26): key 0 teal, value 0 stock, 1 off, 2 white (set_max = 2).
const SETTINGS = {
  teal: { key: 0, values: ['stock', 'off', 'white'] },
};
// Reply fields (C:6-7, 127; diag_dump.py:385-386 names): status, source (0 defaults, 1 0x67D000, 2 0x67F000).
const STATUS = ['ok', 'bad key/value', 'flash write failed'];
const SOURCE = ['defaults', '0x67D000', '0x67F000'];

// Timeouts: diag_dump/amidi use 2 s for a reply (ui-patch.md:590). A SET that changes a value erases and reprograms
// a 4 KB sector in the main loop (settings-storage.md:124-128), so it gets longer. Both are guesses, see the report.
const GET_TIMEOUT_MS = 2000;
const SET_TIMEOUT_MS = 4000;

class PitikMidiError extends Error {
  constructor(code, message) {
    super(message);
    this.name = 'PitikMidiError';
    this.code = code;
  }
}
// codes: no-webmidi, permission, midi-failed, no-device, timeout, bad-reply, bad-value, flash-failed, closed

const messages = {
  'no-webmidi': 'This browser has no Web MIDI. Use Chrome or Edge.',
  permission: 'MIDI access was refused. Allow MIDI (including system exclusive) for this page and try again.',
  'midi-failed': 'The browser could not start MIDI.',
  'no-device': 'No Ampero Mini found. Connect it by USB, switch it on and close the Ampero Editor.',
  timeout: 'The Mini did not answer. Stock firmware and Pitik 1.0.0 do not support live settings. Check GLOBAL > About for Pitik 1.1.0, close the Ampero Editor and other MIDI browser tabs, then reconnect.',
  'bad-reply': 'The Mini sent a reply this page does not understand.',
  'bad-value': 'That setting or value does not exist.',
  'flash-failed': 'The Mini could not save the setting. It is applied until the next power-off.',
  closed: 'The MIDI connection was closed.',
};

function isSupported(nav = globalThis.navigator) {
  return !!nav && typeof nav.requestMIDIAccess === 'function';
}

function fail(code, detail) {
  return new PitikMidiError(code, detail ? `${messages[code]} (${detail})` : messages[code]);
}

// Build the request frame (C:113-117: id at 9..12, key at 13, value at 14, F7 after; a GET has no payload,
// ui-patch.md:590 `... 11 00 02 7A 00 F7`).
function buildGet() {
  return Uint8Array.from([...HDR, KIND_REQUEST, ...ID_GET, 0xF7]);
}
function buildSet(key, value) {
  return Uint8Array.from([...HDR, KIND_REQUEST, ...ID_SET, key, value, 0xF7]);
}

// Parse a complete SysEx. Returns null if it is not a settings reply (other traffic), else
// { cmd, status, source, seq, values }. Layout: ... 12 00 02 <79|7A> 00 <status> <source> <seq & 0x7F> <n> <n values> F7
// (settings-storage.md:131-133; C:127).
function parseReply(sx) {
  if (sx.length < REPLY_FIXED + 1 || sx[0] !== 0xF0 || sx[sx.length - 1] !== 0xF7) return null;
  for (let i = 0; i < 4; i++) if (sx[i] !== HDR[i]) return null;
  if (sx[8] !== KIND_REPLY || sx[9] !== 0x00 || sx[10] !== 0x02 || sx[12] !== 0x00) return null;
  const cmd = sx[11];
  if (cmd !== CMD_SET && cmd !== CMD_GET) return null;
  const p = sx.subarray(REPLY_FIXED, sx.length - 1);
  if (p.length < 4 || p.length !== 4 + p[3]) throw fail('bad-reply', `length ${sx.length}`);
  return { cmd, status: p[0], source: p[1], seq: p[2], values: Array.from(p.subarray(4)) };
}

function decode(r) {
  const out = { status: STATUS[r.status] ?? r.status, source: SOURCE[r.source] ?? r.source, seq: r.seq };
  for (const [name, def] of Object.entries(SETTINGS)) {
    const v = r.values[def.key];
    if (v !== undefined) out[name] = def.values[v] ?? v;
  }
  return out;
}

// Pick the Ampero Mini input and output (same-named pair preferred).
function findPorts(access) {
  const ins = [...access.inputs.values()].filter((p) => p.state !== 'disconnected' && PORT_NAME.test(p.name || ''));
  const outs = [...access.outputs.values()].filter((p) => p.state !== 'disconnected' && PORT_NAME.test(p.name || ''));
  const output = outs[0];
  const input = (output && ins.find((p) => p.name === output.name)) || ins[0];
  return input && output ? { input, output } : null;
}

// Request MIDI with sysex and open the Mini. Resolves to a Connection; rejects with PitikMidiError.
async function connect(nav = globalThis.navigator) {
  if (!isSupported(nav)) throw fail('no-webmidi');
  let access;
  try {
    access = await nav.requestMIDIAccess({ sysex: true });
  } catch (e) {
    // Chrome rejects with SecurityError / NotAllowedError when the user or policy refuses (sysex included).
    if (e && (e.name === 'SecurityError' || e.name === 'NotAllowedError')) throw fail('permission');
    throw fail('midi-failed', e && e.message);
  }
  const ports = findPorts(access);
  if (!ports) throw fail('no-device');
  try {
    await Promise.all([ports.input.open(), ports.output.open()]);
  } catch (e) {
    throw fail('midi-failed', e && e.message);
  }
  return new Connection(access, ports.input, ports.output);
}

class Connection {
  constructor(access, input, output) {
    this.access = access;
    this.input = input;
    this.output = output;
    this.portName = output.name;
    this.waiter = null;       // { cmd, resolve, reject, timer }
    this.queue = Promise.resolve();
    this.buf = [];            // partial SysEx across messages
    this.closed = false;
    this.ondisconnect = null;
    input.onmidimessage = (ev) => this.onData(ev.data);
    // The unit going away mid-session: fail the pending request instead of waiting for the timeout.
    access.onstatechange = (ev) => {
      if (ev.port && ev.port.state === 'disconnected' && ev.port.name === this.portName) {
        const notify = this.ondisconnect;
        this.close();
        if (notify) notify();
      }
    };
  }

  // Bytes 0xF8..0xFF other than F0/F7 are realtime (active sensing, clock) and can arrive inside a SysEx; drop them
  // (diag_dump.py:303 does the same). A SysEx may reach us in several messages; reassemble F0..F7.
  onData(data) {
    for (const b of data) {
      if (b >= 0xF8) continue;
      if (b === 0xF0) this.buf = [b];
      else if (this.buf.length) {
        this.buf.push(b);
        if (b === 0xF7) {
          const sx = Uint8Array.from(this.buf);
          this.buf = [];
          this.onSysex(sx);
        } else if (b >= 0x80) this.buf = [];   // a status byte other than F7 ends the SysEx unterminated
      }
    }
  }

  onSysex(sx) {
    const w = this.waiter;
    if (!w) return;
    let r;
    try {
      r = parseReply(sx);
    } catch (e) {
      return this.settle(e);
    }
    if (r && r.cmd === w.cmd) this.settle(null, r);   // other replies are stale or someone else's: ignore
  }

  settle(err, r) {
    const w = this.waiter;
    if (!w) return;
    this.waiter = null;
    clearTimeout(w.timer);
    err ? w.reject(err) : w.resolve(r);
  }

  fail(err) {
    this.settle(err);
  }

  // One request at a time; the firmware answers a request with one reply of the same id.
  request(frame, cmd, timeoutMs) {
    const run = () => new Promise((resolve, reject) => {
      if (this.closed) return reject(fail('closed'));
      const timer = setTimeout(() => this.settle(fail('timeout', `${timeoutMs} ms`)), timeoutMs);
      this.waiter = { cmd, resolve, reject, timer };
      try {
        this.output.send(frame);
      } catch (e) {
        this.settle(fail('midi-failed', e && e.message));
      }
    });
    const p = this.queue.then(run, run);
    this.queue = p.catch(() => {});
    return p;
  }

  async get() {
    const r = await this.request(buildGet(), CMD_GET, GET_TIMEOUT_MS);
    return decode(this.check(r));
  }

  // set('teal', 'white') or set('teal', 2). Resolves to the settings as the unit reports them after the SET.
  async set(name, value) {
    const def = SETTINGS[name];
    const v = typeof value === 'number' ? value : def && def.values.indexOf(value);
    if (!def || !Number.isInteger(v) || v < 0 || v >= def.values.length) throw fail('bad-value', `${name}=${value}`);
    const r = await this.request(buildSet(def.key, v), CMD_SET, SET_TIMEOUT_MS);
    const out = decode(this.check(r));
    if (out[name] !== def.values[v]) throw fail('bad-reply', `asked ${name}=${def.values[v]}, got ${out[name]}`);
    return out;
  }

  // status 1 = bad key/value, 2 = flash write or read-back failed (C:6-7, settings-storage.md:132).
  check(r) {
    if (r.status === 1) throw fail('bad-value');
    if (r.status === 2) throw fail('flash-failed');
    if (r.source > 2 || r.values.length < 1 || r.values[0] > 2) throw fail('bad-reply');
    if (r.status !== 0) throw fail('bad-reply', `status ${r.status}`);
    return r;
  }

  close() {
    this.closed = true;
    this.fail(fail('no-device'));
    this.ondisconnect = null;
    this.input.onmidimessage = null;
    this.access.onstatechange = null;
    // A port may already be unplugged; still try to release both and let the UI report failures.
    return Promise.allSettled([this.input.close(), this.output.close()]);
  }
}
