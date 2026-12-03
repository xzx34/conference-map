// Screenshot a page of the site once its map has loaded: the link preview (og:image) and the
// picture in the README. Needs Node 22+ (built-in WebSocket) and Google Chrome; no npm packages.
//
//   python3 -m http.server -d site 8766 &
//   node scripts/screenshot.mjs "http://localhost:8766/cs/?lang=zh" /tmp/shot.png 1440 756 2
//   sips -s format jpeg -s formatOptions 82 --resampleWidth 1200 /tmp/shot.png --out site/assets/og.jpg
//
// usage: node scripts/screenshot.mjs <url> <out.png> <width> <height> <device-pixel-ratio>
// The star count is hidden: in a picture it would go out of date.
import {spawn} from 'node:child_process';
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const [url, out, w, h, dpr = '2'] = process.argv.slice(2);
if (!out) { console.error('usage: node scripts/screenshot.mjs <url> <out.png> <width> <height> [dpr]'); process.exit(2); }
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const port = 9333, profile = mkdtempSync(join(tmpdir(), 'conf-map-shot-'));
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  '--hide-scrollbars', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-first-run',
  `--window-size=${w},${h}`, 'about:blank'], {stdio: 'ignore'});
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  let page;
  for (let i = 0; i < 150 && !page; i++) {  // Chrome can take over 10 s to start
    await sleep(200);
    try { page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page'); } catch {}
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0; const waiting = new Map();
  ws.onmessage = e => { const m = JSON.parse(e.data); waiting.get(m.id)?.(m); waiting.delete(m.id); };
  const send = (method, params = {}) => new Promise(res => { waiting.set(++id, res); ws.send(JSON.stringify({id, method, params})); });
  const evaluate = async expression => (await send('Runtime.evaluate', {expression, returnByValue: true})).result?.result?.value;
  await send('Emulation.setDeviceMetricsOverride', {width: +w, height: +h, deviceScaleFactor: +dpr, mobile: false});
  await send('Page.navigate', {url});
  let ready = false;
  for (let i = 0; i < 120 && !ready; i++) { await sleep(250); ready = await evaluate("document.readyState === 'complete' && !document.getElementById('loading')"); }
  if (!ready) throw new Error('the map did not load within 30 s');
  await sleep(2500);  // labels and the first frames of the deadline pulse
  await evaluate("document.getElementById('stars')?.setAttribute('hidden', '')");
  const shot = await send('Page.captureScreenshot', {format: 'png'});
  writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
  console.log('wrote', out);
  ws.close();
} finally {
  chrome.kill();
  await sleep(300);
  rmSync(profile, {recursive: true, force: true});
}
