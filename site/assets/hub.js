/* 顶会地图 · hub page: world "city lights" hero, a mini map and the next
 * deadlines on every discipline card. Static text is already in the HTML;
 * this only paints canvases and fills countdowns. */
{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const DAY = 864e5, KIND = {abstract: '摘要', paper: '全文'};
const LAND = '#0f2d4d', COAST = '#2c5f93', SEA = '#071c33';

function fitProj(W, H, latC = 14){
  let k = W / 360, span = H / k;              // degrees of latitude that fit
  if (span > 150){ k = H / 150; span = 150; }  // very tall boxes: fit by height
  const x0 = (W - 360 * k) / 2, top = latC + span / 2;
  return ([lon, lat]) => [x0 + (lon + 180) * k, (top - lat) * k];
}
function drawLand(ctx, land, P){
  ctx.beginPath();
  for (const poly of land) for (const ring of poly){
    ring.forEach((p, i) => { const [x, y] = P(p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.closePath();
  }
  ctx.fillStyle = LAND; ctx.fill();
  ctx.lineWidth = .6 * devicePixelRatio; ctx.strokeStyle = COAST; ctx.stroke();
}
function drawLights(ctx, pts, P, scale, color){
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (const [lon, lat, n] of pts){
    const [x, y] = P([lon, lat]), r = (2.2 + Math.sqrt(n) * 1.5) * scale;
    const g = ctx.createRadialGradient(x, y, 0, x, y, r * 2.4);
    g.addColorStop(0, color + 'aa'); g.addColorStop(.4, color + '40'); g.addColorStop(1, color + '00');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r * 2.4, 0, 7); ctx.fill();
  }
  ctx.restore();
  ctx.fillStyle = '#ffffff';
  for (const [lon, lat, n] of pts){ const [x, y] = P([lon, lat]); ctx.beginPath(); ctx.arc(x, y, Math.max(1, Math.sqrt(n) * .55) * scale, 0, 7); ctx.fill(); }
}
function paint(canvas, land, pts, opts = {}){
  const dpr = devicePixelRatio || 1, W = canvas.clientWidth * dpr, H = canvas.clientHeight * dpr;
  if (!W || !H) return;
  canvas.width = W; canvas.height = H;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = SEA; ctx.fillRect(0, 0, W, H);
  const P = fitProj(W, H, opts.latC);
  // faint graticule
  ctx.strokeStyle = 'rgba(124,200,255,.07)'; ctx.lineWidth = dpr;
  for (let lon = -180; lon <= 180; lon += 30){ const [x] = P([lon, 0]); ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
  for (let lat = -60; lat <= 90; lat += 30){ const [, y] = P([0, lat]); ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
  drawLand(ctx, land, P);
  drawLights(ctx, pts, P, dpr * (opts.scale || 1), opts.color || '#ff5c8a');
}
function countdown(ms){ const d = Math.floor(ms / DAY); return d >= 1 ? `${d} 天` : `${Math.max(1, Math.floor(ms / 36e5))} 小时`; }
function fillUpcoming(m){
  const t = Date.now();
  for (const d of m.disciplines){
    const ul = document.querySelector(`.card[data-slug="${CSS.escape(d.slug)}"] [data-up]`); if (!ul) continue;
    const up = d.upcoming.filter(u => Date.parse(u.at) > t).slice(0, 2);
    ul.innerHTML = up.length ? up.map(u => { const at = Date.parse(u.at), dt = new Date(at);
      return `<li><span>${esc(u.title)} ${u.year} · ${KIND[u.k] || ''}截止 ${dt.getMonth() + 1}/${dt.getDate()}</span><em>${countdown(at - t)}</em></li>`; }).join('')
      : '<li><span>近期没有已公布的截稿</span></li>';
  }
}
async function start(){
  try{
    const [m, world] = await Promise.all([fetch('data/manifest.json').then(r => r.json()), fetch('assets/geo/countries-110m.json').then(r => r.json())]);
    const obj = world.objects.countries;
    obj.geometries = obj.geometries.filter(g => g.id !== '010');  // drop Antarctica
    const land = topojson.feature(world, obj).features.flatMap(f => !f.geometry ? [] : f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates);
    // a ring that crosses the antimeridian would streak across the canvas: pull its
    // minority side over to the side where most of its points are
    for (const poly of land) for (const ring of poly){
      let lo = 180, hi = -180, sum = 0; for (const p of ring){ lo = Math.min(lo, p[0]); hi = Math.max(hi, p[0]); sum += p[0]; }
      if (hi - lo > 180){ const east = sum > 0; for (const p of ring){ if (east && p[0] < 0) p[0] += 360; if (!east && p[0] > 0) p[0] -= 360; } }
    }
    const shown = new Set([...document.querySelectorAll('.card')].map(c => c.dataset.slug));
    const all = new Map();
    for (const d of m.disciplines) if (shown.has(d.slug)) for (const [lon, lat, n] of d.points){ const k = lon + ',' + lat; all.set(k, [lon, lat, (all.get(k)?.[2] || 0) + n]); }
    const draw = () => {
      paint($('#hero'), land, [...all.values()], {latC: 18, scale: Math.min(1.25, innerWidth / 1200)});
      for (const d of m.disciplines){
        const cv = document.querySelector(`.card[data-slug="${CSS.escape(d.slug)}"] canvas`);
        if (cv) paint(cv, land, d.points, {latC: 12, scale: .55, color: d.slug === 'cs' ? '#ff5c8a' : '#7cc8ff'});
      }
    };
    draw();
    const heroRO = new ResizeObserver(() => draw());
    heroRO.observe($('#hero'));
    fillUpcoming(m);
    setInterval(() => fillUpcoming(m), 60000);
  }catch(err){ console.error(err); }
}
start();
}
