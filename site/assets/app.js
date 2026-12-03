/* Conference Map · discipline page
 * Loads ../data/<slug>.json (built by scripts/build_data.py) and the Natural
 * Earth outlines, renders host cities with MapLibre GL (flat or globe) and a
 * deadline list. Interface text comes from i18n.js (I18N.t). Every value from
 * the data is escaped before it reaches innerHTML. */
{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = u => /^https?:\/\//i.test(u || '') ? esc(u) : '#';
const {t: tr, L} = I18N;
const zh = () => I18N.lang === 'zh';
const DAY = 864e5;
const BASE = document.body.dataset.base || './';
const SLUG = document.body.dataset.slug;
const CONT_ORDER = ['AS','EU','NA','SA','OC','AF','XX'];
const CN = {US:'美国',CN:'中国',HK:'中国香港',MO:'中国澳门',TW:'中国台湾',JP:'日本',KR:'韩国',SG:'新加坡',IN:'印度',VN:'越南',TH:'泰国',MY:'马来西亚',ID:'印度尼西亚',KH:'柬埔寨',AE:'阿联酋',TR:'土耳其',IL:'以色列',QA:'卡塔尔',SA:'沙特阿拉伯',PH:'菲律宾',
  GB:'英国',IE:'爱尔兰',FR:'法国',DE:'德国',IT:'意大利',ES:'西班牙',PT:'葡萄牙',NL:'荷兰',BE:'比利时',LU:'卢森堡',CH:'瑞士',AT:'奥地利',CZ:'捷克',SK:'斯洛伐克',PL:'波兰',HU:'匈牙利',RO:'罗马尼亚',BG:'保加利亚',GR:'希腊',CY:'塞浦路斯',HR:'克罗地亚',SI:'斯洛文尼亚',RS:'塞尔维亚',DK:'丹麦',SE:'瑞典',NO:'挪威',FI:'芬兰',IS:'冰岛',EE:'爱沙尼亚',LV:'拉脱维亚',LT:'立陶宛',MT:'马耳他',RU:'俄罗斯',UA:'乌克兰',
  CA:'加拿大',MX:'墨西哥',CR:'哥斯达黎加',PA:'巴拿马',BB:'巴巴多斯',KN:'圣基茨和尼维斯',CU:'古巴',PR:'波多黎各',BR:'巴西',AR:'阿根廷',CL:'智利',UY:'乌拉圭',CO:'哥伦比亚',PE:'秘鲁',
  AU:'澳大利亚',NZ:'新西兰',ZA:'南非',MA:'摩洛哥',EG:'埃及',KE:'肯尼亚',NG:'尼日利亚',RW:'卢旺达',TN:'突尼斯',ZM:'赞比亚',GH:'加纳',ET:'埃塞俄比亚'};
/* Country name in the interface language (the data carries the English name). */
const country = (cc, en) => zh() ? CN[cc] || en || cc : en || cc;
/* "City, Country"; for a city-state just its name ("Singapore", in Chinese "新加坡"). */
const sameName = (a, b) => { const k = x => String(x || '').toLowerCase().replace('macau', 'macao'); return k(a) === k(b); };
const placeName = (city, cc, en) => sameName(city, en) ? (zh() ? CN[cc] || city : city) : tr('place', city, country(cc, en));
const now0 = new Date(), thisYear = now0.getFullYear();
const WHEN = ['next12', String(thisYear), String(thisYear + 1), 'all'];
const whenLabel = k => k === 'next12' ? tr('when.next12') : k === 'all' ? tr('when.all') : tr('when.year', k);
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const wide = () => innerWidth >= 1024;

let D = null, byId = new Map(), map = null, mapReady = false, cities = [], lastSet = [], popup = null;
const PREF = `conf-map:${SLUG}`;
const st = {when:'next12', open:false, sys:'', levels:{}, subs:[], sort:'ddl', proj: innerWidth < 700 ? 'globe' : 'mercator', q:'', cont:'', month:'', city:'',
  pick:'', focus:''};  // city: the list shows only this city (a dot was clicked); pick: the city with the open popup; focus: the list item that opened it

/* ---------- prefs ---------- */
function loadPrefs(){
  try{
    const v = JSON.parse(localStorage.getItem(PREF) || 'null') || {};
    if (WHEN.includes(v.when)) st.when = v.when;
    if (typeof v.open === 'boolean') st.open = v.open;
    if (typeof v.sys === 'string') st.sys = v.sys;
    if (v.levels && typeof v.levels === 'object') st.levels = v.levels;
    if (Array.isArray(v.subs)) st.subs = v.subs;
    if (v.sort === 'ddl' || v.sort === 'event') st.sort = v.sort;
    if (v.proj === 'globe' || v.proj === 'mercator') st.proj = v.proj;
  }catch{}
}
function savePrefs(){
  try{ localStorage.setItem(PREF, JSON.stringify({when:st.when, open:st.open, sys:st.sys, levels:st.levels, subs:st.subs, sort:st.sort, proj:st.proj})); }catch{}
}

/* ---------- ranking systems ---------- */
const sysDef = () => D.ranks.find(r => r.key === st.sys) || D.ranks[0];
const lvlOf = c => c.rank[sysDef().key] ?? sysDef().levels.at(-1)[0];
const lvlIdx = k => sysDef().levels.findIndex(l => l[0] === k);
const lvlColor = k => (sysDef().levels.find(l => l[0] === k) || [0, 0, '#7b8fa8'])[2];
const lvlLabel = k => L((sysDef().levels.find(l => l[0] === k) || [0, k])[1]);
const subLabel = k => L(D.subs[k]) || k;
const allLevels = () => sysDef().levels.map(l => l[0]);
/* The levels shown: the visitor's choice for this ranking system ([] = all), else its default. */
const selLevels = () => { const all = allLevels(), v = (st.levels[sysDef().key] || sysDef().default).filter(k => all.includes(k)); return v.length ? v : all; };
const allLevelsOn = () => selLevels().length === allLevels().length;

/* ---------- data helpers ---------- */
const ckey = l => l.lat + ',' + l.lon;
const mkey = c => c.start ? c.start.slice(0, 7) : '';
const startOf = c => c.s ?? Date.parse(c.year + '-12-31');
function nextDL(c, t){
  let best = null;
  for (const x of c.dl) if ((x.k === 'paper' || x.k === 'abstract') && x.t && x.t > t && (!best || x.t < best.t)) best = x;
  return best;
}
function prep(){
  for (const c of D.confs){
    c.s = c.start ? Date.parse(c.start + 'T00:00:00') : null;
    c.e = c.end ? Date.parse(c.end + 'T23:59:59') : c.s;
    c.dl = c.dl.map(x => ({...x, t: x.at ? Date.parse(x.at) : null}));
    c.conts = c.locs.length ? [...new Set(c.locs.map(l => l.cont))] : ['XX'];
    // searchable in both languages, whichever one is on screen
    const sub = D.subs[c.sub], subText = sub && typeof sub === 'object' ? `${sub.zh} ${sub.en}` : sub;
    c.hay = [c.title, c.title_zh, c.full, c.society, c.place, c.year, subText, ...c.locs.map(l => `${l.city} ${l.country} ${CN[l.cc] || ''}`)].join(' ').toLowerCase();
    byId.set(c.id, c);
  }
}
/* "Next 12 months" runs to the end of the 11th month after this one: the span of the month chart. */
const winEnd = new Date(thisYear, now0.getMonth() + 12, 1).getTime() - 1;
function inWhen(c, t){
  if (st.when === 'all') return true;
  if (st.when === 'next12') return c.s == null ? c.year >= thisYear && c.year <= new Date(winEnd).getFullYear()
    : c.e >= t - DAY && c.s <= winEnd;
  return String(c.year) === st.when;
}
function base(){
  const t = Date.now(), words = st.q.trim().toLowerCase().split(/\s+/).filter(Boolean), lv = selLevels();
  return D.confs.filter(c => inWhen(c, t) && lv.includes(lvlOf(c)) && (!st.subs.length || st.subs.includes(c.sub))
    && (!st.open || nextDL(c, t)) && words.every(w => c.hay.includes(w)));
}
const byCont = c => !st.cont || c.conts.includes(st.cont);
const byMonth = c => !st.month || mkey(c) === st.month;
const byCity = c => !st.city || c.locs.some(l => ckey(l) === st.city);

/* ---------- formatting ---------- */
const pad = n => String(n).padStart(2, '0');
const md = s => s.split('-').slice(1).map(Number);
function fmtRange(c){
  if (!c.start) return /tbd/i.test(c.date) || !c.date ? tr('dates.tba') : c.date;
  const end = c.end || c.start, [m1, d1] = md(c.start), [m2, d2] = md(end);
  const y1 = c.start.slice(0, 4), y2 = end.slice(0, 4), cross = y1 !== y2;  // "Dec 28, 2027 – Jan 3, 2028"
  return tr('range', cross || y1 !== String(thisYear) ? y1 : '', m1, d1, cross ? y2 : '', m2, d2);
}
function fmtDL(t){ const d = new Date(t); return tr('dl', d.getMonth() + 1, d.getDate(), `${pad(d.getHours())}:${pad(d.getMinutes())}`); }
function countdown(ms){
  if (ms <= 0) return tr('cd.over');
  const d = Math.floor(ms / DAY);
  if (d >= 1) return tr('cd.d', d);
  const h = Math.floor(ms / 36e5), m = Math.floor(ms % 36e5 / 6e4);
  return h ? tr('cd.hm', h, m) : tr('cd.m', m);
}
function status(c, t){
  if (c.e && c.e < t) return tr('st.ended');
  if (c.s && c.s <= t) return tr('st.live');
  return c.dl.some(x => x.t) ? tr('st.closed') : tr('st.tba');
}
const lines = s => s.split('\n').map(x => `<span>${esc(x)}</span>`).join('');  // short labels on two lines
const rad = n => 4.5 + 2.4 * Math.sqrt(n);

/* Re-rendering replaces buttons and list items: keep keyboard focus on the same one. */
function keepFocus(fn){
  const a = document.activeElement, d = a && a !== document.body ? a.dataset : null;
  const k = d && ['id', 'month', 'cont', 'sys', 'lvl', 'sub', 'when', 'open', 'sort'].find(k => k in d);
  fn();
  if (k && !a.isConnected) document.querySelector(`[data-${k}="${CSS.escape(d[k])}"]`)?.focus({preventScroll: true});
}

/* ---------- filter strip ---------- */
const toggle = (arr, v) => arr.includes(v) ? arr.filter(x => x !== v) : [...arr, v];
/* Chips that start with "All" (levels, fields): "All" clears the choice ([]), another chip is
   added or removed, and choosing none or every one of them is the same as "All". */
const pick = (all, sel, v) => { if (!v) return []; const s = toggle(sel, v); return s.length === all.length ? [] : s; };
/* One of: a segmented control. Any of: chips with "All". On or off: a switch. */
function drawFilters(){
  $('#f-when').innerHTML = `<i>${esc(tr('f.when'))}</i><span class="seg">` + WHEN.map(k => `<button type="button" data-when="${k}">${esc(whenLabel(k))}</button>`).join('') + '</span>'
    + `<button class="sw" type="button" role="switch" data-open="1"><span class="track" aria-hidden="true"></span>${esc(tr('open'))}</button>`;
  const sys = $('#f-sys');
  sys.hidden = D.ranks.length < 2;
  sys.innerHTML = `<i>${esc(tr('f.sys'))}</i><span class="seg">` + D.ranks.map(r => `<button type="button" data-sys="${esc(r.key)}">${esc(L(r.name))}</button>`).join('') + '</span>';
  drawLevels();
  $('#f-sub').innerHTML = `<i>${esc(tr('f.sub'))}</i><button class="chip" type="button" data-sub="">${esc(tr('all'))}</button>`
    + Object.keys(D.subs).map(k => `<button class="chip" type="button" data-sub="${esc(k)}">${esc(subLabel(k))}</button>`).join('');
  syncFilters();
}
function drawLevels(){
  $('#f-rank').innerHTML = `<i>${esc(tr(D.ranks.length > 1 ? 'f.rank' : 'f.tier'))}</i><button class="chip" type="button" data-lvl="">${esc(tr('all'))}</button>`
    + sysDef().levels.map(([k, l, c]) =>
    `<button class="chip" type="button" data-lvl="${esc(k)}"><span class="dot" style="background:${esc(c)}"></span>${esc(L(l))}</button>`).join('');
}
function syncFilters(){
  const on = (sel, f, attr = 'aria-pressed') => document.querySelectorAll(sel).forEach(b => b.setAttribute(attr, f(b.dataset)));
  on('[data-when]', d => d.when === st.when);
  on('[data-open]', () => st.open, 'aria-checked');
  on('[data-sys]', d => d.sys === sysDef().key);
  on('[data-lvl]', d => d.lvl ? !allLevelsOn() && selLevels().includes(d.lvl) : allLevelsOn());
  on('[data-sub]', d => d.sub ? st.subs.includes(d.sub) : !st.subs.length);
  on('[data-sort]', d => d.sort === st.sort);
  on('[data-proj]', d => d.proj === st.proj);
}

/* ---------- map ---------- */
function unwrapRings(geo){
  for (const f of geo.features){
    const g = f.geometry; if (!g) continue;
    const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
    for (const poly of polys) for (const ring of poly){
      let lo = 180, hi = -180, sum = 0;
      for (const p of ring){ if (p[0] < lo) lo = p[0]; if (p[0] > hi) hi = p[0]; sum += p[0]; }
      if (hi - lo > 180){ const east = sum > 0; for (const p of ring){ if (east && p[0] < 0) p[0] += 360; if (!east && p[0] > 0) p[0] -= 360; } }
    }
  }
}
/* Mesh lines: split where a line jumps across the antimeridian, and drop the
   artificial cut edges that run along ±180° (Chukotka, Fiji). */
function cleanLines(ml){
  const out = [];
  for (const line of ml.coordinates){
    let cur = [];
    for (let i = 0; i < line.length; i++){
      const p = line[i], q = line[i - 1];
      const cut = q && (Math.abs(p[0] - q[0]) > 180 || (Math.abs(p[0]) > 179.9 && Math.abs(q[0]) > 179.9));
      if (cut){ if (cur.length > 1) out.push(cur); cur = []; }
      cur.push(p);
    }
    if (cur.length > 1) out.push(cur);
  }
  return {type: 'MultiLineString', coordinates: out};
}
function graticule(){
  const lines = [];
  for (let lon = -180; lon <= 180; lon += 30){ const l = []; for (let lat = -80; lat <= 80; lat += 4) l.push([lon, lat]); lines.push(l); }
  for (let lat = -60; lat <= 75; lat += 30){ const l = []; for (let lon = -180; lon <= 180; lon += 4) l.push([lon, lat]); lines.push(l); }
  return {type: 'MultiLineString', coordinates: lines};
}
function buildStyle(world){
  const obj = world.objects.countries;
  obj.geometries = obj.geometries.filter(g => g.id !== '010'); // no Antarctica
  const countries = topojson.feature(world, obj);
  countries.features.forEach(f => { f.id = Number(f.id) || undefined; });
  unwrapRings(countries);
  const coast = cleanLines(topojson.mesh(world, obj, (a, b) => a === b));
  const borders = cleanLines(topojson.mesh(world, obj, (a, b) => a !== b));
  const empty = {type: 'FeatureCollection', features: []};
  return {
    version: 8,
    projection: {type: st.proj},
    glyphs: new URL(BASE, location.href).href + 'assets/lib/fonts/{fontstack}/{range}.pbf',
    sky: {'sky-color': '#0a2240', 'horizon-color': '#1e5d96', 'fog-color': '#0a2240', 'sky-horizon-blend': .6, 'horizon-fog-blend': .8,
          'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 1, 4, .8, 7, 0]},
    sources: {
      grat: {type: 'geojson', data: graticule()},
      countries: {type: 'geojson', data: countries},
      coast: {type: 'geojson', data: coast},
      borders: {type: 'geojson', data: borders},
      cities: {type: 'geojson', data: empty},
    },
    layers: [
      {id: 'sea', type: 'background', paint: {'background-color': '#071c33'}},
      {id: 'grat', type: 'line', source: 'grat', paint: {'line-color': '#0d2a49', 'line-width': .7}},
      {id: 'coast-glow', type: 'line', source: 'coast', paint: {'line-color': '#2a6db0', 'line-opacity': .5,
        'line-width': ['interpolate', ['linear'], ['zoom'], 0, 3, 6, 10], 'line-blur': ['interpolate', ['linear'], ['zoom'], 0, 3, 6, 10]}},
      {id: 'land', type: 'fill', source: 'countries', paint: {'fill-color': ['case', ['boolean', ['feature-state', 'host'], false], '#15406c', '#0f2d4d']}},
      {id: 'borders', type: 'line', source: 'borders', paint: {'line-color': '#21496f', 'line-width': ['interpolate', ['linear'], ['zoom'], 1, .4, 6, 1]}},
      {id: 'coast', type: 'line', source: 'coast', paint: {'line-color': '#3a7ec2', 'line-width': ['interpolate', ['linear'], ['zoom'], 0, .5, 6, 1.4]}},
      {id: 'halo', type: 'circle', source: 'cities', paint: {'circle-radius': ['*', ['get', 'r'], 2.4], 'circle-color': ['get', 'c'], 'circle-blur': 1, 'circle-opacity': .42}},
      {id: 'pulse', type: 'circle', source: 'cities', filter: ['==', ['get', 'soon'], true],
        paint: {'circle-radius': ['+', ['get', 'r'], 6], 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#ff5c8a', 'circle-stroke-width': 1.5, 'circle-stroke-opacity': .7}},
      {id: 'dots', type: 'circle', source: 'cities', paint: {'circle-radius': ['get', 'r'], 'circle-color': ['get', 'c'],
        'circle-stroke-color': ['case', ['get', 'sel'], '#ffffff', '#061629'], 'circle-stroke-width': ['case', ['get', 'sel'], 2.5, 1]}},
      {id: 'labels', type: 'symbol', source: 'cities', layout: {
        'text-field': ['format', ['get', 'name'], {}, ' ', {}, ['to-string', ['get', 'n']], {'text-color': '#7cc8ff'}],
        'text-font': ['Noto Sans Medium'], 'text-size': ['interpolate', ['linear'], ['zoom'], 1, 11.5, 5, 13.5],
        'text-variable-anchor': ['left', 'right', 'top', 'bottom'], 'text-radial-offset': ['+', .55, ['/', ['get', 'r'], 13]],
        'text-justify': 'auto', 'symbol-sort-key': ['-', 0, ['get', 'n']], 'text-padding': 2},
        paint: {'text-color': '#eef5fb', 'text-halo-color': '#061629', 'text-halo-width': 1.6, 'text-halo-blur': .4}},
    ],
  };
}
/* On a wide screen the list floats over the right of the map. Beside it the map keeps up to 134px
   for labels, less where the whole world would otherwise not fit (1024-1240px, iPads lying down). */
const padding = () => {
  if (!wide()) return {top: 40, bottom: 90, left: 40, right: 70};
  const panel = Math.min(innerWidth * .4, 400) + 16, spare = innerWidth - panel - 90 - 560;
  return {top: 50, bottom: 80, left: 90, right: panel + Math.max(24, Math.min(134, spare))};
};
function fitView(animate = true){
  if (!map) return;
  const pts = cities.map(o => [o.lon, o.lat]);
  const spanLon = pts.length ? Math.max(...pts.map(p => p[0])) - Math.min(...pts.map(p => p[0])) : 360;
  const opts = {padding: padding(), duration: animate && !reduceMotion ? 900 : 0, maxZoom: st.cont ? 5 : 3.2};
  if (pts.length && (st.cont || spanLon < 250)){
    const b = new maplibregl.LngLatBounds(pts[0], pts[0]);
    pts.forEach(p => b.extend(p));
    map.fitBounds(b, opts);
  } else if (st.proj === 'globe'){
    map.easeTo({center: [15, 28], zoom: wide() ? 1.7 : innerWidth < 700 ? .9 : 1.3, padding: opts.padding, duration: opts.duration});
  } else {
    map.fitBounds([[-160, -48], [178, 70]], opts);
  }
}
function drawCities(set){
  const m = new Map(), t = Date.now();
  for (const c of set) for (const l of c.locs){
    if (st.cont && l.cont !== st.cont) continue;
    const k = ckey(l);
    let o = m.get(k);
    if (!o){ o = {k, lat: l.lat, lon: l.lon, cc: l.cc, num: l.num, country: l.country, names: {}, confs: []}; m.set(k, o); }
    o.names[l.city] = (o.names[l.city] || 0) + 1;
    if (!o.confs.includes(c)) o.confs.push(c);
  }
  cities = [...m.values()];
  for (const o of cities){
    o.name = Object.entries(o.names).sort((a, b) => b[1] - a[1])[0][0];
    o.best = o.confs.reduce((r, c) => lvlIdx(lvlOf(c)) < lvlIdx(r) ? lvlOf(c) : r, sysDef().levels.at(-1)[0]);
    o.soon = o.confs.some(c => { const n = nextDL(c, t); return n && n.t - t < 14 * DAY; });
    o.confs.sort((a, b) => startOf(a) - startOf(b));
  }
  if (st.city && !m.has(st.city)) st.city = '';
  if (st.pick && !m.has(st.pick)) st.pick = st.focus = '';
  if (!mapReady) return;
  map.getSource('cities').setData(cityGeo());
  map.removeFeatureState({source: 'countries'});
  for (const num of new Set(cities.map(o => o.num).filter(Boolean))) map.setFeatureState({source: 'countries', id: num}, {host: true});
}
const cityGeo = () => ({type: 'FeatureCollection', features: cities.map(o => ({type: 'Feature',
  properties: {k: o.k, name: o.name, n: o.confs.length, r: rad(o.confs.length), c: lvlColor(o.best), soon: o.soon, sel: o.k === st.pick},
  geometry: {type: 'Point', coordinates: [o.lon, o.lat]}}))});
function popupHtml(o){
  return `<div class="pop"><h3>${esc(placeName(o.name, o.cc, o.country))}</h3><ul>` + o.confs.map(c =>
    `<li><a href="${safeUrl(c.link)}" target="_blank" rel="noopener"><i style="background:${esc(lvlColor(lvlOf(c)))}"></i>${esc(c.title)} ${c.year}</a><span>${esc(fmtRange(c))}</span></li>`).join('') + '</ul></div>';
}
const labelPopup = () => popup?.getElement()?.querySelector('.maplibregl-popup-close-button')?.setAttribute('aria-label', tr('popup.close'));
/* A click on a dot opens its popup and narrows the list to that city; a click on a list item
   (focus = its id) opens the popup of its city and leaves the list as it is. */
function openCity(k, {fly = false, nearLng = null, focus = ''} = {}){
  const o = cities.find(o => o.k === k); if (!o) return;
  if (popup){ const old = popup; popup = null; old.remove(); }
  if (!focus) st.city = k; else if (st.city !== k) st.city = '';
  st.pick = k; st.focus = focus;
  map.getSource('cities').setData(cityGeo());
  // Zoomed out, several copies of the world are on screen: anchor the popup on
  // the copy that was clicked, not the one MapLibre would pick (maybe under the list).
  const lon = nearLng == null ? o.lon : o.lon + 360 * Math.round((nearLng - o.lon) / 360);
  const p = popup = new maplibregl.Popup({maxWidth: '330px', offset: rad(o.confs.length) + 6, focusAfterOpen: false})
    .setLngLat([lon, o.lat]).setHTML(popupHtml(o)).addTo(map);
  p.cityKey = k;
  // closing the popup also clears the city filter it stands for
  p.on('close', () => {
    if (popup !== p) return;
    popup = null; st.pick = st.focus = '';
    if (st.city === k) st.city = '';
    map.getSource('cities').setData(cityGeo()); renderList();
  });
  labelPopup();
  if (fly) map.easeTo({center: [o.lon, o.lat], zoom: Math.max(map.getZoom(), 4), padding: padding(), duration: reduceMotion ? 0 : 800});
  renderList();
}
let pulseRaf = 0;
function pulse(ts){
  pulseRaf = requestAnimationFrame(pulse);
  if (!mapReady || document.hidden || !cities.some(o => o.soon) || pulse.last && ts - pulse.last < 40) return;
  pulse.last = ts;
  const p = (ts % 1800) / 1800;
  map.setPaintProperty('pulse', 'circle-radius', ['+', ['get', 'r'], 3 + p * 16]);
  map.setPaintProperty('pulse', 'circle-stroke-opacity', .85 * (1 - p));
}
function initMap(world){
  map = new maplibregl.Map({container: 'map', style: buildStyle(world), center: [15, 25], zoom: 1, minZoom: 0, maxZoom: 9,
    attributionControl: false, renderWorldCopies: true, dragRotate: false, pitchWithRotate: false, touchPitch: false,
    locale: {'Map.Title': tr('map'), 'Popup.Close': tr('popup.close')}});
  map.touchZoomRotate.disableRotation();
  map.on('load', () => {
    mapReady = true;
    drawCities(lastSet);
    fitView(false);
    $('#loading')?.remove();
    if (!reduceMotion) pulse(0);
  });
  map.on('mouseenter', 'dots', () => { map.getCanvas().style.cursor = 'pointer'; });
  map.on('mouseleave', 'dots', () => { map.getCanvas().style.cursor = ''; });
  map.on('click', 'dots', e => { const f = e.features[0]; if (f) openCity(f.properties.k, {nearLng: e.lngLat.lng}); });
  map.on('error', e => console.warn('map:', e.error?.message || e));
}

/* ---------- tallies ---------- */
function drawTally(set){
  const tc = {};
  for (const c of set) for (const k of c.conts) tc[k] = (tc[k] || 0) + 1;
  const max = Math.max(1, ...Object.values(tc));
  $('#tally').innerHTML = CONT_ORDER.filter(k => tc[k] || st.cont === k).map(k =>
    `<button type="button" class="trow" data-cont="${k}" aria-pressed="${st.cont === k}"><span>${esc(tr('cont.' + k))}</span><span><i class="bar" style="width:${(tc[k] || 0) / max * 100}%"></i></span><span class="n">${tc[k] || 0}</span></button>`
  ).join('') || `<p class="empty">${esc(tr('empty'))}</p>`;
}
function monthKeys(set){
  const keys = [], push = (y, m) => keys.push(`${y}-${pad(m)}`);
  if (st.when === 'next12'){
    // this month (or the month a conference still running began) to 11 months ahead
    const first = set.reduce((f, c) => { const k = mkey(c); return k && k < f ? k : f; }, `${thisYear}-${pad(now0.getMonth() + 1)}`);
    const last = new Date(winEnd);
    let [y, m] = first.split('-').map(Number);
    while (y < last.getFullYear() || (y === last.getFullYear() && m <= last.getMonth() + 1)){ push(y, m); if (++m > 12){ m = 1; y++; } }
  }
  else if (st.when === 'all'){
    const ks = set.map(mkey).filter(Boolean).sort();
    if (ks.length){ let [y, m] = ks[0].split('-').map(Number); const [y2, m2] = ks.at(-1).split('-').map(Number);
      while (y < y2 || (y === y2 && m <= m2)){ push(y, m); if (++m > 12){ m = 1; y++; } } }
  } else for (let m = 1; m <= 12; m++) push(st.when, m);
  return keys;
}
function drawMonths(all, set){
  const keys = monthKeys(all), mc = {};
  for (const c of set){ const k = mkey(c); if (k) mc[k] = (mc[k] || 0) + 1; }
  const max = Math.max(1, ...keys.map(k => mc[k] || 0)), dense = keys.length > 14;
  $('#months').innerHTML = keys.map((k, i) => {
    const [y, m] = k.split('-'), n = mc[k] || 0, first = i === 0 || m === '01';
    const lab = dense && !['01','04','07','10'].includes(m) && !first ? '' : esc(tr('month', +m));
    return `<button type="button" class="mbtn" data-month="${k}" aria-pressed="${st.month === k}" title="${esc(tr('ym.n', y, +m, n))}"><span class="n">${n || ''}</span><span class="col" style="height:${n / max * 60}%"></span><span class="m">${lab || '&nbsp;'}</span><span class="yy">${first ? y : '&nbsp;'}</span></button>`;
  }).join('');
}

/* ---------- list ---------- */
function item({c, n}, t){
  // a place the geocoder could not resolve is shown as written, not as "venue TBA"
  const where = c.locs.length ? c.locs.map(l => placeName(l.city, l.cc, l.country)).join(' / ')
    : c.online ? tr('online') : /^\s*(tbd|tba|tbc)?\s*$/i.test(c.place) ? tr('venue.tba') : c.place;
  const ddl = st.sort === 'ddl' && n;
  const big = ddl ? `<b data-at="${n.t}">${countdown(n.t - t)}</b>` : c.start ? `<b>${tr('md', ...md(c.start))}</b>` : `<b>${esc(tr('tbd'))}</b>`;
  const small = n ? (ddl ? `<span>${esc(tr('kind.' + n.k))}${n.round > 1 ? esc(tr('round', n.round)) : ''}</span><span>${esc(fmtDL(n.t))}</span>`
    : tr('due', n.k, Math.max(1, Math.floor((n.t - t) / DAY)))) : lines(status(c, t));
  const cls = (ddl && n.t - t < 7 * DAY ? ' soon' : !n && st.sort === 'ddl' ? ' past' : '') + (c.id === st.focus ? ' on' : '');
  const lv = lvlOf(c), tip = n ? tr('official', n.raw, c.tz) : '';
  // second line: the Chinese name in Chinese, the full official name in English
  const alt = c.title_zh ? (zh() ? c.title_zh : c.full) : '';
  return `<li class="item${cls}" data-id="${esc(c.id)}" tabindex="0"><div class="when" title="${esc(tip)}">${big}${small}</div>`
    + `<div class="what"><div class="nm"><a href="${safeUrl(c.link)}" target="_blank" rel="noopener" title="${esc(c.full)}">${esc(c.title)} ${c.year}</a>`
    + `<span class="rk" style="background:${esc(lvlColor(lv))}">${esc(lvlLabel(lv))}</span><span class="sub">${esc(subLabel(c.sub))}</span></div>`
    + (alt ? `<span class="alt">${esc(alt)}</span>` : '')
    + `<p><em>${esc(where)}</em> · ${esc(fmtRange(c))}${c.hybrid ? ' · ' + esc(tr('hybrid')) : ''}</p></div></li>`;
}
function renderList(){ keepFocus(drawList); }
function drawList(){
  const t = Date.now(), rows = lastSet.filter(byCity).map(c => ({c, n: nextDL(c, t)}));
  let html;
  if (st.sort === 'ddl'){
    const open = rows.filter(r => r.n).sort((a, b) => a.n.t - b.n.t);
    const rest = rows.filter(r => !r.n).sort((a, b) => startOf(a.c) - startOf(b.c));
    html = open.map(r => item(r, t)).join('') + (rest.length ? `<li class="sep">${esc(tr('sep', rest.length))}</li>` + rest.map(r => item(r, t)).join('') : '');
  } else html = rows.sort((a, b) => startOf(a.c) - startOf(b.c)).map(r => item(r, t)).join('');
  $('#list').innerHTML = html || `<li class="empty">${esc(tr('empty'))}</li>`;
  const nCity = new Set(rows.flatMap(r => r.c.locs.map(ckey))).size;
  const nOpen = rows.filter(r => r.n).length;
  $('#summary').innerHTML = tr('summary', rows.length, nCity, nOpen);
  const act = [];
  if (st.q.trim()) act.push(['q', tr('chip.q', st.q.trim())]);
  if (st.cont) act.push(['cont', tr('cont.' + st.cont)]);
  if (st.month) act.push(['month', tr('ym', st.month.slice(0, 4), +st.month.slice(5))]);
  if (st.city){ const o = cities.find(o => o.k === st.city); if (o) act.push(['city', tr('chip.city', o.name)]); }
  $('#active').innerHTML = act.map(([k, l]) => `<button type="button" data-clear="${k}" aria-label="${esc(tr('clear', l))}">${esc(l)} ×</button>`).join('');
}
function drawFoot(){
  $('#pfoot').innerHTML = tr(SLUG === 'cs' ? 'foot.cs' : 'foot.curated') + (zh() ? '' : ' ') + tr('foot.common')
    + (D ? ` <span>${tr('foot.gen', esc(D.generated.slice(0, 10)))}</span>` : '');
}

/* ---------- render ---------- */
function render(opts){ if (D) keepFocus(() => draw(opts)); }
function draw({refit = false} = {}){
  const B = base();
  syncFilters();
  drawTally(B.filter(byMonth));
  drawMonths(B, B.filter(byCont));
  lastSet = B.filter(c => byCont(c) && byMonth(c));
  drawCities(lastSet);
  if (popup?.isOpen()){  // refresh the open popup, or close it if its city is filtered out
    const o = cities.find(o => o.k === popup.cityKey);
    if (o){ popup.setHTML(popupHtml(o)); labelPopup(); } else { const old = popup; popup = null; old.remove(); st.pick = st.focus = ''; }
  }
  if (refit) fitView();
  drawList();
  savePrefs();
}

/* ---------- events ---------- */
document.querySelector('.filters').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const d = b.dataset;
  if (d.when){ st.when = d.when; st.month = ''; }
  else if (d.open) st.open = !st.open;
  else if (d.sys){ st.sys = d.sys; drawLevels(); }
  else if ('lvl' in d) st.levels = {...st.levels, [sysDef().key]: pick(allLevels(), allLevelsOn() ? [] : selLevels(), d.lvl)};
  else if ('sub' in d) st.subs = pick(Object.keys(D.subs), st.subs, d.sub);
  else return;
  render();
});
$('#tally').addEventListener('click', e => { const b = e.target.closest('[data-cont]'); if (!b) return; st.cont = st.cont === b.dataset.cont ? '' : b.dataset.cont; st.city = ''; popup?.remove(); render({refit: true}); });
$('#months').addEventListener('click', e => { const b = e.target.closest('[data-month]'); if (!b) return; st.month = st.month === b.dataset.month ? '' : b.dataset.month; render(); });
$('#active').addEventListener('click', e => {
  const b = e.target.closest('[data-clear]'); if (!b) return;
  const k = b.dataset.clear;
  if (k === 'q'){ st.q = ''; $('#q').value = ''; } else st[k] = '';
  if (k === 'city'){ popup?.remove(); if (mapReady) map.getSource('cities').setData(cityGeo()); renderList(); }
  else render({refit: k === 'cont'});
});
document.querySelector('.lh .seg').addEventListener('click', e => { const b = e.target.closest('[data-sort]'); if (!b) return; st.sort = b.dataset.sort; syncFilters(); renderList(); savePrefs(); });
$('#proj').addEventListener('click', e => {
  const b = e.target.closest('[data-proj]'); if (!b || !mapReady) return;
  st.proj = b.dataset.proj; map.setProjection({type: st.proj}); syncFilters(); savePrefs(); fitView();
});
$('#zin').addEventListener('click', () => map?.zoomIn());
$('#zout').addEventListener('click', () => map?.zoomOut());
let qTimer;
$('#q').addEventListener('input', e => { clearTimeout(qTimer); qTimer = setTimeout(() => { st.q = e.target.value; st.city = ''; render(); }, 150); });
function focusConf(li){
  const c = byId.get(li.dataset.id); if (!c || !mapReady) return;
  const l = c.locs.find(l => ckey(l) === st.city) || c.locs.find(l => !st.cont || l.cont === st.cont); if (!l) return;
  if (!wide()) document.querySelector('.stage').scrollIntoView({behavior: reduceMotion ? 'auto' : 'smooth', block: 'start'});
  openCity(ckey(l), {fly: true, focus: c.id});
}
$('#list').addEventListener('click', e => { if (e.target.closest('a')) return; const li = e.target.closest('.item'); if (li) focusConf(li); });
$('#list').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.classList.contains('item')) focusConf(e.target); });
setInterval(() => {
  const t = Date.now(), els = [...document.querySelectorAll('[data-at]')];
  if (els.some(el => +el.dataset.at <= t)) render();  // a deadline just passed: move it out of the open list
  else els.forEach(el => { el.innerHTML = countdown(+el.dataset.at - t); });
}, 30000);
let loadErr = null;
const showLoadErr = () => { const el = $('#loading'); if (el && loadErr){ el.removeAttribute('data-t'); el.textContent = tr('failed', loadErr === 'nomaplib' ? tr('nomaplib') : loadErr); } };
document.addEventListener('langchange', () => {
  drawFoot();
  showLoadErr();
  map?.getCanvas().setAttribute('aria-label', tr('map'));
  if (!D) return;
  keepFocus(drawFilters);
  render();
});

/* ---------- boot ---------- */
async function fetchJSON(url, label){
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  if (!res.body?.getReader) return res.json();
  const reader = res.body.getReader(), parts = []; let got = 0;
  for (;;){
    const {done, value} = await reader.read(); if (done) break;
    parts.push(value); got += value.length;
    const el = $('#loading'); if (el) el.textContent = tr(label, (got / 1024).toFixed(0));
  }
  const buf = new Uint8Array(got); let off = 0;
  for (const p of parts){ buf.set(p, off); off += p.length; }
  return JSON.parse(new TextDecoder().decode(buf));
}
async function start(){
  loadPrefs();
  drawFoot();
  try{
    D = await fetchJSON(`${BASE}data/${SLUG}.json`, 'loading.data');
    if (!D.ranks.some(r => r.key === st.sys)) st.sys = D.ranks[0].key;
    st.subs = st.subs.filter(s => s in D.subs);
    prep();
    drawFilters();
    render();
    drawFoot();
    const world = await fetchJSON(`${BASE}assets/geo/countries-50m.json`, 'loading.map');
    if (!window.maplibregl) throw new Error('nomaplib');
    initMap(world);
  }catch(err){
    loadErr = err.message;
    showLoadErr();
    console.error(err);
  }
}
/* Star count on the GitHub link in the top bar. The last count shows at once, then GitHub is asked
   again on every page load and every return to the tab, at most once a minute (GitHub itself caches
   the count for a minute, and answers 60 requests an hour per IP without a token). Coming back
   after clicking the link always asks, so a new star shows up right away. When GitHub cannot be
   reached the link keeps the last count it had, or none. */
function stars(){
  const a = $('#star'), el = $('#stars'), KEY = 'conf-map:stars';
  if (!a || !el) return;
  const url = `https://api.github.com/repos${new URL(a.href).pathname}`;
  const show = n => { el.hidden = !(n > 0); el.textContent = n > 0 ? n.toLocaleString('en-US') : ''; };
  let asked = 0, clicked = false;  // asked: when GitHub was last asked, by this page or another
  try{
    const c = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (typeof c?.n === 'number'){ show(c.n); asked = c.t || 0; }
  }catch{}
  const refresh = () => {
    if (!clicked && Date.now() - asked < 6e4) return;
    clicked = false;
    asked = Date.now();
    fetch(url, {cache: 'reload'})
      .then(r => r.ok ? r.json() : null)
      .then(j => {
        const n = j?.stargazers_count;
        if (typeof n !== 'number') return;
        show(n);
        try{ localStorage.setItem(KEY, JSON.stringify({n, t: Date.now()})); }catch{}
      })
      .catch(() => {});
  };
  a.addEventListener('click', () => { clicked = true; });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  refresh();
}

/* On a narrow screen the discipline bar scrolls sideways: show the current discipline in it. */
function centerNav(){
  const bar = $('.disc'), cur = bar?.querySelector('[aria-current]');
  if (!cur || bar.scrollWidth <= bar.clientWidth) return;
  const b = bar.getBoundingClientRect(), c = cur.getBoundingClientRect();
  bar.scrollLeft += c.left - b.left - (b.width - c.width) / 2;
}
start();
stars();
centerNav();
document.addEventListener('langchange', centerNav);
}
