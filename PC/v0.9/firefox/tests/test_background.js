const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const code = fs.readFileSync(path.join(__dirname, '..', 'background.js'), 'utf8');
let tab = {id: 1, windowId: 2, url: 'https://example.test/login'};
let focused = true;
let messages = [];
const port = {onMessage: {addListener() {}}, onDisconnect: {addListener() {}}, postMessage() {}};
const browser = {
  runtime: {connectNative: () => port},
  tabs: {query: async () => [tab], sendMessage: async (id, message, options) => {messages.push({id, message, options}); return {ok: true};}},
  windows: {getLastFocused: async () => ({id: 2, focused})}
};
const context = vm.createContext({browser, setTimeout() {}});
vm.runInContext(code, context);
const command = (name, operation = '11'.repeat(16)) => context.dispatch({id: '22'.repeat(16), command: name, operation, lengths: {username: 8, password: 10}});
(async () => {
  assert.equal(await command('username'), true);
  assert.equal(messages[0].options.frameId, 0);
  assert.equal(await command('password'), true);
  tab = {...tab, id: 3};
  assert.equal(await command('password'), false);
  tab = {...tab, id: 1};
  focused = false;
  assert.equal(await command('check'), false);
  focused = true;
  tab = {...tab, url: 'https://example.test/changed'};
  assert.equal(await command('password'), false);
  assert.equal(await context.dispatch({id: '22'.repeat(16), command: 'username', operation: 'bad', lengths: null}), false);
  assert.equal(await command('finish'), true);
  assert.equal(await command('password'), false);
  console.log('Firefox background checks passed: bound tab/window/URL, top frame, malformed operation and cleanup.');
})().catch(error => { console.error(error); process.exitCode = 1; });
