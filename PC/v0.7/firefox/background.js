let port = null;
let target = null;
let running = false;
async function dispatch(message) {
  if (!message || Object.keys(message).sort().join(',') !== 'command,id,lengths,operation' || !/^[0-9a-f]{32}$/.test(message.id) || !/^[0-9a-f]{32}$/.test(message.operation)) return false;
  if (message.command === 'finish') {
    if (target) await browser.tabs.sendMessage(target.id, message, {frameId: 0}).catch(() => {});
    target = null;
    return true;
  }
  const tabs = await browser.tabs.query({active: true, currentWindow: true});
  const focused = await browser.windows.getLastFocused();
  const tab = tabs[0];
  if (!tab || !focused.focused || tab.windowId !== focused.id || !/^(https?:|file:)/.test(tab.url || '')) return false;
  if (message.command === 'username') target = {id: tab.id, url: tab.url, operation: message.operation};
  if (!target || target.id !== tab.id || target.url !== tab.url || target.operation !== message.operation) return false;
  const result = await browser.tabs.sendMessage(tab.id, message, {frameId: 0});
  if (!result || result.ok !== true) { target = null; return false; }
  return true;
}
function connect() {
  port = browser.runtime.connectNative('pico_vault_focus');
  port.onMessage.addListener(async message => {
    if (running) { port.postMessage({id: message.id, ok: false}); return; }
    running = true;
    let ok = false;
    try { ok = await dispatch(message); } catch (_) { target = null; }
    try { port.postMessage({id: message.id, ok}); } catch (_) {}
    running = false;
  });
  port.onDisconnect.addListener(() => { target = null; setTimeout(connect, 1500); });
}
connect();
