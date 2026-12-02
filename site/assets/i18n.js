/* Conference Map · interface language (zh / en).
 *
 * Loaded in <head>, so the language is settled before the body is painted.
 * Each page calls I18N.apply() right after its markup; app.js reads I18N.t()
 * and redraws when the "langchange" event fires.
 *
 *   data-t="key"        text from the table below
 *   data-t-ph="key"     placeholder from the table
 *   data-t-aria="key"   aria-label from the table
 *   data-t-title="key"  title (tooltip) from the table
 *   data-zh / data-en   page-specific text written by scripts/build_pages.py
 *
 * Language: ?lang=zh|en, else the visitor's last choice, else the browser. */
(() => {
const STORE = 'conf-map:lang';
const REPO = 'https://github.com/xzx34/conference-map';
const REPORT = `${REPO}/issues/new?template=report.yml`;  // form in .github/ISSUE_TEMPLATE/report.yml
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const s = (n, one, many) => n === 1 ? one : many;

const S = {
  zh: {
    'lang': 'EN', 'lang.aria': 'EN: Switch to English', 'star': 'Star', 'star.title': '在 GitHub 上给本项目点 Star',
    'nav': '学科', 'search': '搜索会议、城市或国家', 'filters': '筛选',
    'f.when': '时间', 'f.sys': '分级标准', 'f.rank': '等级', 'f.tier': '级别', 'f.sub': '领域',
    'when.next12': '未来 12 个月', 'when.year': y => `${y}年`, 'when.all': '全部', 'open': '仍可投稿', 'all': '全部',
    'map': '会议举办城市地图', 'proj': '投影', 'proj.flat': '平面', 'proj.globe': '球面', 'zoom.in': '放大', 'zoom.out': '缩小',
    'panel': '会议列表', 'by.cont': '按大洲', 'by.month': '按月份',
    'sort': '排序', 'sort.ddl': '截稿', 'sort.event': '会期', 'popup.close': '关闭', 'tbd': '待定',
    'loading': '正在加载…', 'loading.data': kb => `正在加载会议数据… ${kb} KB`, 'loading.map': kb => `正在加载地图… ${kb} KB`,
    'failed': m => `加载失败：${m}`, 'nomaplib': '地图库',
    'cont.AS': '亚洲', 'cont.EU': '欧洲', 'cont.NA': '北美洲', 'cont.SA': '南美洲', 'cont.OC': '大洋洲', 'cont.AF': '非洲', 'cont.XX': '线上或待定',
    'kind.abstract': '摘要', 'kind.paper': '全文', 'round': n => ` 第 ${n} 轮`,
    'due': (k, d) => `<span>${k === 'abstract' ? '摘要' : '全文'}</span><span>${d} 天后截止</span>`,
    'cd.d': d => `${d}<small>天</small>`, 'cd.hm': (h, m) => `${h}<small>时</small>${m}<small>分</small>`, 'cd.m': m => `${m}<small>分</small>`,
    'cd.over': '已截稿',
    'st.ended': '已结束', 'st.live': '进行中', 'st.closed': '已截稿', 'st.tba': '暂无截稿信息',
    'online': '线上', 'venue.tba': '地点待定', 'dates.tba': '日期待定', 'hybrid': '可线上参会',
    'place': (city, country) => `${city}，${country}`,
    'official': (raw, tz) => `官方截止时间：${raw} ${tz}`.trim(),
    'summary': (n, c, o) => `<b>${n}</b> 场会议 · <b>${c}</b> 座城市 · <b>${o}</b> 场仍可投稿`,
    'sep': n => `已截稿或暂无截稿信息 · ${n} 场，按会期排列`,
    'empty': '没有符合条件的会议',
    'chip.q': q => `搜索：${q}`, 'chip.city': c => `城市：${c}`, 'clear': l => `清除筛选：${l}`,
    'range': (sy, m1, d1, ey, m2, d2) => {  // sy: start year to show, ey: end year when it differs
      const p = sy ? `${sy}年` : '';
      if (ey) return `${p}${m1}月${d1}日–${ey}年${m2}月${d2}日`;
      if (m1 === m2) return d1 === d2 ? `${p}${m1}月${d1}日` : `${p}${m1}月${d1}–${d2}日`;
      return `${p}${m1}月${d1}日–${m2}月${d2}日`;
    },
    'md': (m, d) => `${m}/${d}`,
    'dl': (m, d, hm) => `${m}/${d} ${hm}`,
    'month': m => `${m}月`, 'ym': (y, m) => `${y}年${m}月`, 'ym.n': (y, m, n) => `${y}年${m}月：${n} 场`,
    'foot.cs': '会议数据来自 <a href="https://github.com/ccfddl/ccf-deadlines">ccf-deadlines</a>，每日同步。',
    'foot.curated': '会议信息由人工整理，每届均附官方来源。',
    'foot.common': '城市坐标来自 <a href="https://www.geonames.org/">GeoNames</a>（CC BY 4.0）。截稿时间按本地时区显示，投稿前请以会议官网为准。',
    'foot.gen': d => `数据更新于 ${d} · <a href="${REPO}">GitHub</a> · <a href="${REPORT}">报错</a>`,
  },
  en: {
    'lang': '中文', 'lang.aria': '中文：切换到中文', 'star': 'Star', 'star.title': 'Star this project on GitHub',
    'nav': 'Disciplines', 'search': 'Search conferences, cities, countries', 'filters': 'Filters',
    'f.when': 'Time', 'f.sys': 'Ranking', 'f.rank': 'Rank', 'f.tier': 'Tier', 'f.sub': 'Field',
    'when.next12': 'Next 12 months', 'when.year': y => `${y}`, 'when.all': 'All', 'open': 'Open for submissions', 'all': 'All',
    'map': 'Map of host cities', 'proj': 'Projection', 'proj.flat': 'Flat', 'proj.globe': 'Globe', 'zoom.in': 'Zoom in', 'zoom.out': 'Zoom out',
    'panel': 'Conference list', 'by.cont': 'By continent', 'by.month': 'By month',
    'sort': 'Sort by', 'sort.ddl': 'Deadline', 'sort.event': 'Conference date', 'popup.close': 'Close', 'tbd': 'TBA',
    'loading': 'Loading…', 'loading.data': kb => `Loading conferences… ${kb} KB`, 'loading.map': kb => `Loading map… ${kb} KB`,
    'failed': m => `Failed to load: ${m}`, 'nomaplib': 'map library',
    'cont.AS': 'Asia', 'cont.EU': 'Europe', 'cont.NA': 'North America', 'cont.SA': 'South America', 'cont.OC': 'Oceania', 'cont.AF': 'Africa', 'cont.XX': 'Online or TBA',
    'kind.abstract': 'Abstract', 'kind.paper': 'Paper', 'round': n => ` R${n}`,
    'due': (k, d) => `<span>${k === 'abstract' ? 'Abstract' : 'Paper'}</span><span>in ${d} ${s(d, 'day', 'days')}</span>`,
    'cd.d': d => `${d}<small>d</small>`, 'cd.hm': (h, m) => `${h}<small>h</small> ${m}<small>m</small>`, 'cd.m': m => `${m}<small>m</small>`,
    'cd.over': 'Closed',
    'st.ended': 'Ended', 'st.live': 'Ongoing', 'st.closed': 'Closed', 'st.tba': 'Deadline\nnot listed',
    'online': 'Online', 'venue.tba': 'Venue TBA', 'dates.tba': 'Dates TBA', 'hybrid': 'Hybrid',
    'place': (city, country) => `${city}, ${country}`,
    'official': (raw, tz) => `Official deadline: ${raw} ${tz}`.trim(),
    'summary': (n, c, o) => `<b>${n}</b> ${s(n, 'conference', 'conferences')} · <b>${c}</b> ${s(c, 'city', 'cities')} · <b>${o}</b> open`,
    'sep': n => `Closed or no deadline listed · ${n}, by conference date`,
    'empty': 'No conferences match these filters',
    'chip.q': q => `Search: ${q}`, 'chip.city': c => `City: ${c}`, 'clear': l => `Clear filter: ${l}`,
    'range': (sy, m1, d1, ey, m2, d2) => {
      const a = `${MON[m1 - 1]} ${d1}`;
      if (ey) return `${a}, ${sy} – ${MON[m2 - 1]} ${d2}, ${ey}`;
      const r = m1 === m2 ? (d1 === d2 ? a : `${a}–${d2}`) : `${a} – ${MON[m2 - 1]} ${d2}`;
      return sy ? `${r}, ${sy}` : r;
    },
    'md': (m, d) => `<small>${MON[m - 1]}</small> ${d}`,
    'dl': (m, d, hm) => `${MON[m - 1]} ${d}, ${hm}`,
    'month': m => MON[m - 1], 'ym': (y, m) => `${MON[m - 1]} ${y}`, 'ym.n': (y, m, n) => `${MON[m - 1]} ${y}: ${n} ${s(n, 'conference', 'conferences')}`,
    'foot.cs': 'Conference data from <a href="https://github.com/ccfddl/ccf-deadlines">ccf-deadlines</a>, synced daily.',
    'foot.curated': 'Conference data compiled by hand; every edition links to an official source.',
    'foot.common': 'City coordinates from <a href="https://www.geonames.org/">GeoNames</a> (CC BY 4.0). Deadlines are shown in your local time zone; check the official site before submitting.',
    'foot.gen': d => `Updated ${d} · <a href="${REPO}">GitHub</a> · <a href="${REPORT}">Report a mistake</a>`,
  },
};

const ok = l => l === 'zh' || l === 'en';
function initial(){
  const q = new URLSearchParams(location.search).get('lang');
  if (ok(q)) return q;
  try { const v = localStorage.getItem(STORE); if (ok(v)) return v; } catch {}
  const pref = (navigator.languages && navigator.languages[0]) || navigator.language || 'zh';
  return /^zh\b/i.test(pref) ? 'zh' : 'en';
}
let lang = initial();

function t(key, ...args){
  const v = S[lang][key] ?? S.zh[key];
  if (v === undefined) return key;
  return typeof v === 'function' ? v(...args) : v;
}
/* A data label: a plain string, or {zh, en}. */
const L = x => x && typeof x === 'object' ? (x[lang] ?? x.zh ?? x.en ?? '') : (x ?? '');

function apply(){
  document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en';
  document.querySelectorAll('[data-t]').forEach(el => { el.textContent = t(el.dataset.t); });
  document.querySelectorAll('[data-t-ph]').forEach(el => { el.placeholder = t(el.dataset.tPh); });
  document.querySelectorAll('[data-t-aria]').forEach(el => { el.setAttribute('aria-label', t(el.dataset.tAria)); });
  document.querySelectorAll('[data-t-title]').forEach(el => { el.title = t(el.dataset.tTitle); });
  document.querySelectorAll('[data-zh]').forEach(el => { el.textContent = el.dataset[lang] ?? el.dataset.zh; });
  const b = document.getElementById('lang');
  if (b) b.lang = lang === 'zh' ? 'en' : 'zh-CN';  // the button names the other language
  // a language given in the URL travels with the links to the other disciplines
  const inUrl = new URLSearchParams(location.search).has('lang');
  document.querySelectorAll('a.brand, nav.disc a').forEach(a => {
    const u = new URL(a.getAttribute('href'), location.href);
    if (inUrl) u.searchParams.set('lang', lang); else u.searchParams.delete('lang');
    a.setAttribute('href', u.pathname + u.search);
  });
}
function set(next){
  if (!ok(next) || next === lang) return;
  lang = next;
  let stored = true;
  try { localStorage.setItem(STORE, lang); } catch { stored = false; }
  const u = new URL(location.href);
  if (u.searchParams.has('lang') || !stored){ u.searchParams.set('lang', lang); history.replaceState(history.state, '', u); }
  apply();
  document.dispatchEvent(new CustomEvent('langchange', {detail: lang}));
}
document.addEventListener('click', e => { if (e.target.closest('#lang')) set(lang === 'zh' ? 'en' : 'zh'); });
document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en';

window.I18N = {get lang(){ return lang; }, t, L, apply, set};
})();
