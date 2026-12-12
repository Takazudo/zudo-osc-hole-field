// Owner-review screenshots of the built instrument preview at deviceScaleFactor 2 (Node + globally installed Playwright).
//   node project/osc-hole-field/instrument-preview/render_views.mjs OUT_DIR PREFIX
// Writes OUT_DIR/PREFIX-overview.png, PREFIX-exploded.png and PREFIX-jr-copper.png (JR in focus, close on its copper).
// Loads the built page from disk only; fails on a console error or any network request other than the page.
import {createRequire} from 'node:module';
import {fileURLToPath, pathToFileURL} from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
import {execSync} from 'node:child_process';

const require = createRequire(import.meta.url);
let playwright;
try { playwright = require('playwright'); } catch {
  playwright = require(path.join(execSync('npm root -g').toString().trim(), 'playwright'));
}
const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../../..');
const [outDir, prefix] = process.argv.slice(2);
if (!outDir || !prefix) { console.error('usage: render_views.mjs OUT_DIR PREFIX'); process.exit(2); }
fs.mkdirSync(outDir, {recursive: true});
const url = pathToFileURL(path.join(repo, 'doc/public/assets/osc-hole-field/instrument-3d.html')).href;
const browser = await playwright.chromium.launch();
const page = await (await browser.newContext({viewport: {width: 1440, height: 900}, deviceScaleFactor: 2})).newPage();
const errors = [], requests = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', e => errors.push('pageerror: ' + e.message));
page.on('request', r => requests.push(r.url()));
await page.goto(url);
await page.waitForFunction(() => window.__preview, null, {timeout: 120000});
await page.evaluate(() => window.__preview.ready);
const shot = async name => {
  await page.evaluate(() => window.__preview.idle());
  const f = path.join(outDir, `${prefix}-${name}.png`);
  await page.screenshot({path: f});
  console.log(f, fs.statSync(f).size);
};
await page.evaluate(() => { window.__preview.setMode('assembled'); window.__preview.view('hero', 10); });
await shot('overview');
await page.evaluate(() => { window.__preview.setMode('exploded'); window.__preview.setExplode(0.8); window.__preview.view('hero', 10); });
await shot('exploded');
// JR close-up: focus JR, open its card, then select a part in the dense M4B area so the camera frames copper around it
await page.evaluate(() => window.__preview.focusBoard('osc-jack-right'));
await page.evaluate(() => window.__preview.idle());
const hit = await page.evaluate(() => window.__preview.find('U8402').find(h => h.board === 'osc-jack-right'));
if (hit) await page.evaluate(h => window.__preview.select(h.board, h.ref), hit);
await shot('jr-copper');
const external = requests.filter(u => u !== url && !u.startsWith('blob:') && !u.startsWith('data:'));
await browser.close();
if (errors.length || external.length) { console.error('FAIL', errors.slice(0, 3), external.slice(0, 3)); process.exit(1); }
console.log('PASS views');
