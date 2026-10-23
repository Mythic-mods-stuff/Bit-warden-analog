(() => {
  if (globalThis.__picoVaultFocus) return;
  let context = null;
  const visible = field => {
    if (!(field instanceof HTMLInputElement) || !field.isConnected || field.disabled || field.readOnly || field.closest('[inert], [aria-hidden="true"]') || !field.getClientRects().length) return false;
    const rect = field.getBoundingClientRect();
    if (rect.width < 8 || rect.height < 8 || rect.bottom <= 0 || rect.top >= innerHeight || rect.right <= 0 || rect.left >= innerWidth) return false;
    for (let node = field; node instanceof Element; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.visibility !== 'visible' || Number(style.opacity) === 0) return false;
    }
    const hit = document.elementFromPoint(Math.max(0, Math.min(innerWidth - 1, rect.left + rect.width / 2)), Math.max(0, Math.min(innerHeight - 1, rect.top + rect.height / 2)));
    return hit === field;
  };
  const distance = (a, b) => {
    const parents = new Map();
    let node = a;
    let depth = 0;
    while (node) { parents.set(node, depth++); node = node.parentNode; }
    node = b;
    depth = 0;
    while (node && !parents.has(node)) { depth++; node = node.parentNode; }
    return node ? depth + parents.get(node) : Infinity;
  };
  const active = field => document.hasFocus() && document.activeElement === field && visible(field);
  function handle(message) {
    const {command, operation} = message;
    if (typeof operation !== 'string' || !/^[0-9a-f]{32}$/.test(operation)) return false;
    if (command === 'finish') { context = null; return true; }
    if (command === 'username') {
      context = null;
      const username = document.activeElement;
      if (!active(username) || !['text', 'email', 'tel'].includes(username.type)) return false;
      const scope = username.form || username.closest('main, section, article, [role="dialog"]') || document.body;
      let candidates = [...scope.querySelectorAll('input[type="password"]')].filter(field => visible(field) && field.form === username.form && !field.autocomplete.includes('new-password'));
      const current = candidates.filter(field => field.autocomplete === 'current-password');
      if (current.length === 1) candidates = current;
      if (!candidates.length) return false;
      const ranked = candidates.map(field => ({field, score: distance(username, field)})).sort((a, b) => a.score - b.score);
      if (ranked.length > 1 && ranked[0].score === ranked[1].score) return false;
      const password = ranked[0].field;
      const lengths = message.lengths;
      if (!lengths || Object.keys(lengths).sort().join(',') !== 'password,username' || ![lengths.username, lengths.password].every(n => Number.isInteger(n) && n >= 1 && n <= 512)) return false;
      if (username.maxLength >= 0 && lengths.username > username.maxLength || password.maxLength >= 0 && lengths.password > password.maxLength) return false;
      context = {operation, username, password, url: location.href, expires: Date.now() + 90000, phase: 'username'};
      username.select();
      return active(username);
    }
    if (!context || context.operation !== operation || context.url !== location.href || Date.now() >= context.expires || !visible(context.username) || !visible(context.password) || context.password.type !== 'password' || context.password.form !== context.username.form) return false;
    if (command === 'password') {
      if (!active(context.username)) return false;
      context.password.focus({preventScroll: true});
      context.password.select();
      context.phase = 'password';
      return active(context.password);
    }
    if (command === 'check') return active(context[context.phase]);
    return false;
  }
  globalThis.__picoVaultFocus = {handle};
  if (typeof browser !== 'undefined' && browser.runtime) {
    browser.runtime.onMessage.addListener((message, sender) => {
      if (sender.id !== browser.runtime.id) return Promise.resolve({ok: false});
      return Promise.resolve({ok: handle(message)});
    });
  }
})();
