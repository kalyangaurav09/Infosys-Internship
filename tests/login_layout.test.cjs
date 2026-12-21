const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

test('successful sign-in restores the workspace layout', () => {
  const source = fs.readFileSync(path.join(__dirname, '..', 'app.js'), 'utf8');
  const start = source.indexOf('function render(){');
  const end = source.indexOf('\n  function modal(', start);
  assert.ok(start >= 0 && end > start);
  const classes = new Set();
  const elements = { '#page-title': {}, '#view': {} };
  let dashboards = 0;
  const context = {
    token: '', page: 'dashboard', console,
    document: { body: { classList: {
      add: name => classes.add(name), remove: name => classes.delete(name),
    } } },
    $: selector => elements[selector], $$: () => [],
    renderLogin: () => classes.add('auth-locked'),
    profile: () => {}, dashboard: () => dashboards++,
    issuesPage: () => {}, boardPage: () => {}, backlogPage: () => {},
    sprintsPage: () => {}, releasesPage: () => {}, analyticsPage: () => {},
    reportsPage: () => {}, teamPage: () => {}, integrationsPage: () => {},
  };
  vm.runInNewContext(source.slice(start, end) + '; render();', context);
  assert.ok(classes.has('auth-locked'));
  context.token = 'signed-in';
  vm.runInNewContext('render()', context);
  assert.ok(!classes.has('auth-locked'));
  assert.equal(dashboards, 1);
  assert.equal(elements['#page-title'].textContent, 'Dashboard');
});
