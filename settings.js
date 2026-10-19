// Live settings use the same port and frames as the prototype; enable SET only after a successful GET.
'use strict';
(function () {
  const $ = id => document.getElementById(id);
  let conn = null;
  function clearSelection() {
    for (const b of document.querySelectorAll('[data-teal]')) b.setAttribute('aria-pressed', 'false');
  }
  function error(e) {
    $('led-error').textContent = e.message;
    $('led-error').hidden = false;
  }
  function disconnected() {
    conn = null;
    $('colours').disabled = true;
    $('disconnect').disabled = true;
    clearSelection();
    $('led-status').textContent = 'Disconnected. Connect the Mini again to read its setting.';
  }
  async function run(fn, connecting = false) {
    $('connect').disabled = true;
    $('disconnect').disabled = true;
    $('colours').disabled = true;
    $('led-error').hidden = true;
    clearSelection();
    $('led-status').textContent = connecting ? 'Connecting and reading the Mini...' : 'Saving on the Mini...';
    try {
      const s = await fn();
      if (!conn || conn.closed) return;
      $('led-status').textContent = `Teal LEDs: ${s.teal}. ${connecting ? 'Setting read from the Mini.' : 'Saved on the Mini.'}`;
      document.querySelector(`[data-teal=${s.teal}]`).setAttribute('aria-pressed', 'true');
      $('colours').disabled = false;
    } catch (e) {
      $('led-status').textContent = 'Setting not confirmed. Reconnect to read the Mini before changing it.';
      error(e);
      if (conn) await conn.close();
      conn = null;
    } finally {
      $('connect').disabled = false;
      $('disconnect').disabled = !conn || conn.closed;
    }
  }
  if (!isSupported()) {
    $('unsupported').textContent = messages['no-webmidi'];
    $('unsupported').hidden = false;
    return;
  }
  $('panel').hidden = false;
  $('connect').addEventListener('click', () => run(async () => {
    if (conn) await conn.close();
    conn = await connect();
    conn.ondisconnect = disconnected;
    return conn.get();
  }, true));
  $('disconnect').addEventListener('click', async () => {
    $('connect').disabled = true;
    $('disconnect').disabled = true;
    $('colours').disabled = true;
    $('led-error').hidden = true;
    $('led-status').textContent = 'Disconnecting...';
    const results = await conn.close();
    disconnected();
    $('connect').disabled = false;
    if (results.some(r => r.status === 'rejected')) {
      $('led-status').textContent = 'Port release not confirmed.';
      error(new Error('Close this tab before opening the editor or installer.'));
    } else {
      $('led-status').textContent = 'Disconnected from the Mini. Close this tab before opening the editor or installer.';
    }
  });
  for (const b of document.querySelectorAll('[data-teal]')) {
    b.addEventListener('click', () => run(() => conn.set('teal', b.dataset.teal)));
  }
})();
