// Tworzy tests/fixtures/js_parity.json: wyniki parsera z przepisy/laczona-lista.html (JavaScript)
// dla zestawu przykładów. Test test_parity.py sprawdza, że Python daje to samo.
// Użycie: node tests/gen_js_fixture.js
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '../../laczona-lista.html'), 'utf8');
const start = html.indexOf('/* ================= Jednostki i ilości');
const end = html.indexOf('/* ================= Stan i zapis');
const api = new Function(html.slice(start, end) + '\nreturn { parseRecipe, parseQty, formatQ, nameKey, categoryOf };')();
const corpus = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/corpus.json'), 'utf8'));
const out = {
  recipes: corpus.recipes.map(t => api.parseRecipe(t)),
  qty: corpus.qty.map(t => { const q = api.parseQty(t); return { q, f1: api.formatQ(q, 1), f3: api.formatQ(q, 2.37), force: api.formatQ(q, 1, true) }; }),
  names: corpus.names.map(n => ({ key: api.nameKey(n), cat: api.categoryOf(n) }))
};
fs.writeFileSync(path.join(__dirname, 'fixtures/js_parity.json'), JSON.stringify(out, null, 1));
console.log('zapisano', out.recipes.length, 'przepisów,', out.qty.length, 'ilości,', out.names.length, 'nazw');
