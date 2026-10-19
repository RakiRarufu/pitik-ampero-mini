"""Playwright checks for the Pitik live LED settings page.

    uv run --with playwright==1.63.0 python3 tools/check_settings.py

A fake navigator.requestMIDIAccess answers like patch_ui_settings.c does (reply layout: settings-storage.md:131).
Scenarios: read, set (all three values, bad value, flash failure), no device, no sysex permission, timeout, pre-1.1.0
firmware (no answer), stray/chunked traffic, no Web MIDI. Also: no request leaves the page's origin, no script errors,
no inline script in index.html.
"""
import glob
import http.server
import json
import pathlib
import re
import sys
import threading

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent.parent

FAKE = r"""
(() => {
  const cfg = %s;
  if (cfg.nowebmidi) { delete Navigator.prototype.requestMIDIAccess; return; }
  const fw = { teal: cfg.teal ?? 0, src: cfg.src ?? 0, seq: cfg.seq ?? 0 };
  window.__sent = [];
  window.__closed = [];
  const input = { name: 'Ampero Mini MIDI 1', id: 'in1', type: 'input', state: 'connected', onmidimessage: null,
                  open: async () => input,
                  close: async () => { window.__closed.push('input'); console.debug('closed:input');
                    if (cfg.closefail) throw new Error('input close failed'); return input; } };
  const emit = (bytes) => input.onmidimessage && input.onmidimessage({ data: Uint8Array.from(bytes) });
  const reply = (cmd, st) => {
    const hdr = [0xF0, 0x21, 0x25, 0x7F, 0x4D, 0x50, 0x2D, 0x32, 0x12, 0x00, 0x02, cmd, 0x00];
    return [...hdr, st, cfg.badreply ? 9 : fw.src, fw.seq & 0x7F, 1, fw.teal, 0xF7];
  };
  const deliver = (bytes) => {
    if (cfg.chunked) { emit(bytes.slice(0, 9)); emit([0xFE]); emit(bytes.slice(9, 15)); emit(bytes.slice(15)); }
    else emit(bytes);
  };
  const output = { name: 'Ampero Mini MIDI 1', id: 'out1', type: 'output', state: 'connected', open: async () => output,
    close: async () => { window.__closed.push('output'); console.debug('closed:output'); return output; },
    send(data) {
      window.__sent.push(Array.from(data));
      console.debug('sent:' + JSON.stringify(Array.from(data)));
      if (cfg.silent) return;
      const f = Array.from(data);
      // firmware side (patch_ui_settings.c settings_req): F0 21 25 .. byte 8 == 0x11, id = bytes 9..12 BE
      if (f[0] !== 0xF0 || f[1] !== 0x21 || f[2] !== 0x25 || f[8] !== 0x11) return;
      const id = (f[9] << 24 | f[10] << 16 | f[11] << 8 | f[12]) >>> 0;
      if (id !== 0x27900 && id !== 0x27A00) return;
      let st = 0;
      if (cfg.stray) {   // traffic that is not the awaited reply: a Hotone version reply and the other command's reply
        emit([0xF0, 0x21, 0x25, 0x7F, 0x4D, 0x50, 0x2D, 0x32, 0x12, 0x00, 0x02, 0x09, 0x00, 0x01, 0xF7]);
        emit([0xF0, 0x21, 0x25, 0x7F, 0x4D, 0x50, 0x2D, 0x32, 0x12, 0x00, 0x02, id === 0x27900 ? 0x7A : 0x79, 0x00, 0, 0, 0, 1, 2, 0xF7]);
      }
      if (id === 0x27900) {
        const k = f[13], v = f[14];
        if (k >= 1 || v > 2) st = 1;
        else if (cfg.flashfail) st = 2;
        else if (fw.teal !== v || !fw.src) { fw.teal = v; fw.src = fw.src === 1 ? 2 : 1; fw.seq++; }
      }
      setTimeout(() => deliver(reply(id === 0x27900 ? 0x79 : 0x7A, st)), cfg.delay ?? 5);
    } };
  const access = { sysexEnabled: true, inputs: new Map(cfg.nodevice ? [] : [['in1', input]]),
                   outputs: new Map(cfg.nodevice ? [] : [['out1', output]]), onstatechange: null };
  window.__access = access;
  navigator.requestMIDIAccess = async (opts) => {
    window.__opts = opts;
    if (cfg.deny) throw new DOMException('sysex refused', 'SecurityError');
    return access;
  };
})();
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(HERE), **k)

    def log_message(self, *a):
        pass


def exe():
    for p in sorted(glob.glob('/opt/pw-browsers/chromium-*/chrome-linux/chrome')):
        return p
    return None


def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{srv.server_port}/index.html'
    origin = f'http://127.0.0.1:{srv.server_port}'
    fails = []

    def check(name, cond, extra=''):
        print(('ok   ' if cond else 'FAIL ') + name + (f'  {extra}' if extra and not cond else ''))
        if not cond:
            fails.append(name)

    html = (HERE / 'index.html').read_text()
    check('no inline script', not re.search(r'<script(?![^>]*\bsrc=)', html) and not re.search(r'\son\w+\s*=', html))
    check('CSP: no network', "connect-src 'none'" in html and "default-src 'none'" in html)

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe())

        def open_page(cfg):
            ctx = b.new_context()
            page = ctx.new_page()
            page.errors, page.reqs = [], []
            page.on('pageerror', lambda e: page.errors.append(str(e)))
            page.on('console', lambda m: m.type == 'error' and page.errors.append(m.text))
            page.on('request', lambda r: page.reqs.append(r.url))
            page.add_init_script(FAKE % json.dumps(cfg))
            page.goto(url)
            return page

        def err(page):
            return page.locator('#led-error').inner_text() if page.locator('#led-error').is_visible() else ''

        # 1. read
        pg = open_page({'teal': 1, 'src': 2, 'seq': 5})
        pg.click('#connect')
        pg.wait_for_selector('[data-teal][aria-pressed=true]')
        check('read: status shows off from 0x67F000', pg.inner_text('#led-status') == 'Teal LEDs: off. Setting read from the Mini.',
              pg.inner_text('#led-status'))
        sent = pg.evaluate('window.__sent')
        check('read: GET frame bytes', sent == [[0xF0, 0x21, 0x25, 0x7F, 0x4D, 0x50, 0x2D, 0x32, 0x11, 0, 2, 0x7A, 0, 0xF7]],
              sent)
        check('read: sysex requested', pg.evaluate('window.__opts') == {'sysex': True})
        check('read: off is pressed', pg.get_attribute('[data-teal=off]', 'aria-pressed') == 'true')

        # 2. set white, off, stock (state persists in the fake like the unit's flash)
        for name, val in (('white', 2), ('off', 1), ('stock', 0)):
            pg.click(f'[data-teal={name}]')
            pg.wait_for_selector(f'[data-teal={name}][aria-pressed=true]')
            check(f'set {name}: SET frame', pg.evaluate('window.__sent')[-1] ==
                  [0xF0, 0x21, 0x25, 0x7F, 0x4D, 0x50, 0x2D, 0x32, 0x11, 0, 2, 0x79, 0, 0, val, 0xF7], pg.evaluate('window.__sent')[-1])
        check('set: status line', pg.inner_text('#led-status').startswith('Teal LEDs: stock'), pg.inner_text('#led-status'))
        check('set: no error shown', err(pg) == '', err(pg))
        check('page: no script errors', not pg.errors, pg.errors)
        check('page: no request outside origin', all(u.startswith(origin) for u in pg.reqs), pg.reqs)
        pg.context.close()

        # Explicit disconnect releases both Web MIDI ports without changing the saved setting.
        pg = open_page({'teal': 2, 'src': 1})
        traffic = []
        pg.on('console', lambda m: traffic.append(m.text) if m.type == 'debug' else None)
        check('disconnect: disabled until connected', pg.is_disabled('#disconnect'))
        check('builder: runtime is the default', pg.is_checked('input[value=runtime]'))
        pg.click('#connect')
        pg.wait_for_selector('[data-teal=white][aria-pressed=true]')
        before = sum(t.startswith('sent:') for t in traffic)
        with pg.expect_navigation(wait_until='load'):
            pg.click('#disconnect')
        pg.wait_for_selector('#disconnect:disabled')
        check('disconnect: closes both ports before reload', sorted(t for t in traffic if t.startswith('closed:')) ==
              ['closed:input', 'closed:output'])
        check('disconnect: no MIDI messages sent', sum(t.startswith('sent:') for t in traffic) == before)
        check('disconnect: clears selection and disables SET', pg.is_disabled('[data-teal=white]') and
              pg.locator('[data-teal][aria-pressed=true]').count() == 0)
        check('disconnect: reload resets page without reconnecting', pg.inner_text('#led-status') ==
              "Connect to read the Mini's current setting." and pg.input_value('#file') == '')
        pg.click('#connect')
        pg.wait_for_selector('[data-teal=white][aria-pressed=true]')
        check('disconnect: reconnect reads unchanged saved colour', not pg.is_disabled('#disconnect'))
        pg.context.close()

        pg = open_page({'closefail': True})
        pg.click('#connect')
        pg.wait_for_selector('#colours:not([disabled])')
        pg.click('#disconnect')
        pg.wait_for_selector('#led-error:not([hidden])')
        check('disconnect failure: both ports attempted', sorted(pg.evaluate('window.__closed')) == ['input', 'output'])
        check('disconnect failure: close-tab recovery, SET disabled', 'Close this tab' in err(pg) and
              pg.is_disabled('[data-teal=white]') and 'not confirmed' in pg.inner_text('#led-status'))
        check('disconnect failure: no script errors', not pg.errors, pg.errors)
        pg.context.close()

        # 3. module API: direct calls, bad value, flash failure, stray and chunked replies, queueing
        pg = open_page({'stray': True, 'chunked': True})
        r = pg.evaluate("""async () => {
          const m = window;
          const c = await m.connect();
          const out = {};
          out.get = await c.get();
          const both = await Promise.all([c.set('teal', 'white'), c.set('teal', 'off')]);
          out.both = both.map(x => x.teal);
          out.final = (await c.get()).teal;
          try { await c.set('teal', 'purple'); } catch (e) { out.bad = e.code; }
          try { await c.set('nope', 'off'); } catch (e) { out.bad2 = e.code; }
          return out;
        }""")
        check('api: stray + chunked replies handled, first GET = stock/defaults', r['get']['teal'] == 'stock' and r['get']['source'] == 'defaults', r)
        check('api: concurrent SETs are serialised in order', r['both'] == ['white', 'off'] and r['final'] == 'off', r)
        check('api: bad value rejected locally', r['bad'] == 'bad-value' and r['bad2'] == 'bad-value', r)
        pg.context.close()

        pg = open_page({'flashfail': True})
        pg.click('#connect')
        pg.wait_for_selector('#colours:not([disabled])')
        pg.click('[data-teal=white]')
        pg.wait_for_selector('#led-error:not([hidden])')
        check('flash failure (status 2) message', 'could not save' in err(pg), err(pg))
        pg.context.close()

        # firmware status 1 (the page cannot send a bad value, so drive the module directly with a raw value)
        pg = open_page({})
        r = pg.evaluate("""async () => {
          const m = window; const c = await m.connect();
          try { await c.set('teal', 3); } catch (e) { return e.code; }
        }""")
        check('api: value 3 rejected before sending', r == 'bad-value', r)
        sent = pg.evaluate('window.__sent')
        check('api: nothing sent for value 3', sent == [], sent)
        pg.context.close()

        pg = open_page({'badreply': True})
        pg.click('#connect')
        pg.wait_for_selector('#led-error:not([hidden])')
        check('invalid source refused; SET stays disabled', 'does not understand' in err(pg) and pg.is_disabled('[data-teal=white]'))
        pg.context.close()

        # 4. no device
        pg = open_page({'nodevice': True})
        pg.click('#connect')
        pg.wait_for_selector('#led-error:not([hidden])')
        check('no device message', 'No Ampero Mini found' in err(pg), err(pg))
        pg.context.close()

        # 5. no sysex permission
        pg = open_page({'deny': True})
        pg.click('#connect')
        pg.wait_for_selector('#led-error:not([hidden])')
        check('permission message', 'MIDI access was refused' in err(pg), err(pg))
        pg.context.close()

        # 6. timeout (pre-1.1.0 firmware never answers a settings id); shorten the wait by calling the module
        pg = open_page({'silent': True})
        r = pg.evaluate("""async () => {
          const m = window; const c = await m.connect(); const t = performance.now();
          try { await c.get(); } catch (e) { return [e.code, e.message, Math.round(performance.now() - t)]; }
        }""")
        check('timeout: code timeout after about 2 s', r and r[0] == 'timeout' and 1900 <= r[2] < 2600, r)
        pg.click('#connect')
        pg.wait_for_selector('#led-error:not([hidden])', timeout=6000)
        check('timeout keeps SET disabled', pg.is_disabled('[data-teal=white]'))
        check('timeout message on the page', 'did not answer' in err(pg), err(pg))
        pg.context.close()

        # 7. unplugged during a request: fails at once, not after the timeout
        pg = open_page({'silent': True})
        r = pg.evaluate("""async () => {
          const m = window; const c = await m.connect(); const t = performance.now();
          setTimeout(() => window.__access.onstatechange({ port: { name: 'Ampero Mini MIDI 1', state: 'disconnected' } }), 100);
          try { await c.get(); } catch (e) { return [e.code, Math.round(performance.now() - t)]; }
        }""")
        check('unplug: no-device fast', r and r[0] == 'no-device' and r[1] < 1000, r)
        pg.context.close()

        # Idle unplug disables SET; reconnect reads again before enabling the controls.
        pg = open_page({})
        pg.click('#connect')
        pg.wait_for_selector('[data-teal][aria-pressed=true]')
        pg.evaluate("window.__access.onstatechange({port:{name:'Ampero Mini MIDI 1',state:'disconnected'}})")
        check('idle unplug disables colours', pg.is_disabled('[data-teal=white]') and 'Disconnected' in pg.inner_text('#led-status'))
        pg.click('#connect')
        pg.wait_for_selector('#colours:not([disabled])')
        check('reconnect reads current setting', pg.get_attribute('[data-teal=stock]', 'aria-pressed') == 'true')
        pg.context.close()

        pg = open_page({'delay': 250})
        pg.click('#connect')
        check('GET in progress disables SET', pg.is_disabled('[data-teal=white]') and pg.is_disabled('#connect') and pg.is_disabled('#disconnect'))
        pg.wait_for_selector('#colours:not([disabled])')
        pg.click('[data-teal=white]')
        check('SET in progress disables repeated actions', pg.is_disabled('[data-teal=white]') and pg.is_disabled('#disconnect'))
        pg.wait_for_selector('[data-teal=white][aria-pressed=true]')
        pg.context.close()

        # 8. no Web MIDI (Safari, Firefox without add-on)
        pg = open_page({'nowebmidi': True})
        check('no Web MIDI: "Use Chrome or Edge" shown', pg.locator('#unsupported').is_visible() and
              'Use Chrome or Edge' in pg.inner_text('#unsupported'), pg.inner_text('#unsupported'))
        check('no Web MIDI: connect panel hidden', not pg.locator('#panel').is_visible())
        pg.context.close()

        # 9. file:// (public page rule "works from file://")
        ctx = b.new_context()
        pg = ctx.new_page()
        pg.errors = []
        pg.on('console', lambda m: pg.errors.append(m.text) if m.type == 'error' else None)
        pg.add_init_script(FAKE % json.dumps({}))
        pg.goto((HERE / 'index.html').as_uri())
        pg.wait_for_timeout(500)
        check('file://: page loads, no console errors', pg.locator('#panel').is_visible() and not pg.errors)
        pg.click('#connect')
        pg.wait_for_selector('#colours:not([disabled])')
        with pg.expect_navigation(wait_until='load'):
            pg.click('#disconnect')
        check('file://: disconnect refresh resets MIDI controls', pg.url.startswith('file://') and
              pg.is_disabled('[data-teal=white]') and pg.is_disabled('#disconnect') and not pg.errors,
              f'url={pg.url} colours={pg.get_attribute("#colours", "disabled")} disconnect={pg.is_disabled("#disconnect")} errors={pg.errors}')
        ctx.close()
        b.close()

    print('\nPASS' if not fails else f'\nFAIL: {fails}')
    return 1 if fails else 0


sys.exit(main())
