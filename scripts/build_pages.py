#!/usr/bin/env python3
"""Render the static pages from templates/ and site/data/manifest.json.

    site/index.html            hub: every published discipline as a card
    site/<slug>/index.html     one map page per discipline (own title and description)
    site/sitemap.xml, robots.txt   only when --site-url is given

A discipline is published once it has at least --min-series meeting series,
so half-researched disciplines stay off the site until they are filled in.
"""
from __future__ import annotations

import argparse
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SHORT = {"cs": "计算机", "medicine": "医学", "life": "生命科学", "physics": "物理天文", "chemistry": "化学材料",
         "math": "数学统计", "earth": "地球环境", "engineering": "工程技术", "econ": "经济管理", "social": "人文社科"}

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="13" fill="#0f2d4d" stroke="#3a7ec2" stroke-width="1.5"/>'
        '<path d="M3 16h26M16 3c-5 4-5 22 0 26M16 3c5 4 5 22 0 26" fill="none" stroke="#3a7ec2" stroke-width="1"/>'
        '<circle cx="21" cy="11" r="7" fill="#ff5c8a" opacity=".25"/><circle cx="21" cy="11" r="4" fill="#ff5c8a"/></svg>')

e = html.escape


def nav(items, current, prefix, index=""):
    return "".join(
        f'<a href="{prefix}{d["slug"]}/{index}"' + (' aria-current="page"' if d["slug"] == current else "")
        + f'>{e(SHORT.get(d["slug"], d["name"]))}</a>' for d in items)


def fill(tpl: str, **kw) -> str:
    for k, v in kw.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    return tpl


def canonical(site_url, path):
    return f'<link rel="canonical" href="{e(site_url.rstrip("/") + "/" + path)}">' if site_url else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(ROOT, "site"))
    ap.add_argument("--templates", default=os.path.join(ROOT, "templates"))
    ap.add_argument("--min-series", type=int, default=5)
    ap.add_argument("--explicit-index", action="store_true",
                    help="link to .../index.html instead of directory URLs (for hosts without directory indexes)")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", ""),
                    help="public base URL, e.g. https://user.github.io/repo/ (enables canonical links + sitemap)")
    args = ap.parse_args()

    manifest = json.load(open(os.path.join(args.site, "data", "manifest.json"), encoding="utf-8"))
    pub = [d for d in manifest["disciplines"] if d["slug"] == "cs" or d.get("series", 0) >= args.min_series]
    skipped = [d["slug"] for d in manifest["disciplines"] if d not in pub]
    ix = "index.html" if args.explicit_index else ""
    tpl_d = open(os.path.join(args.templates, "discipline.html"), encoding="utf-8").read()
    tpl_h = open(os.path.join(args.templates, "hub.html"), encoding="utf-8").read()

    for d in pub:
        name = d["name"]
        if d["slug"] == "cs":
            title = "计算机顶会地图 · CCF / CORE 会议举办地与截稿倒计时 | 顶会地图"
            source = ('会议数据来自 <a href="https://github.com/ccfddl/ccf-deadlines">ccfddl/ccf-deadlines</a>（MIT），'
                      '每日自动同步。')
        else:
            title = f"{name}学术会议地图 · 旗舰年会举办地与投稿截止 | 顶会地图"
            source = (f'本学科会议由本项目整理（disciplines/{e(d["slug"])}.yml），每届都附有官方来源，'
                      '欢迎提交补充。')
        desc = f"在世界地图上查看{name}领域重要学术会议在哪个城市举办、何时截稿。{d['blurb']}"
        page = fill(tpl_d, TITLE=e(title), DESC=e(desc), SLUG=e(d["slug"]), NAME=e(name), NAME_EN=e(d["name_en"]),
                    BLURB=e(d["blurb"]), NAV=nav(pub, d["slug"], "../", ix), LOGO=LOGO, SOURCE=source, HOME="../" + ix,
                    CANONICAL=canonical(args.site_url, d["slug"] + "/"))
        os.makedirs(os.path.join(args.site, d["slug"]), exist_ok=True)
        with open(os.path.join(args.site, d["slug"], "index.html"), "w", encoding="utf-8") as fh:
            fh.write(page)

    total = sum(d["count"] for d in pub)
    countries = max((d["countries"] for d in pub), default=0)
    cities = len({(p[0], p[1]) for d in pub for p in d["points"]})
    figs = (f'<div><b>{len(pub)}</b>个学科</div><div><b>{total}</b>场会议（{min(d["generated"][:4] for d in pub)} 年起）</div>'
            f'<div><b>{cities}</b>座举办城市</div>')
    cards = "".join(
        f'<a class="card" href="{e(d["slug"])}/{ix}" data-slug="{e(d["slug"])}"><canvas aria-hidden="true"></canvas><div class="body">'
        f'<h2>{e(d["name"])}<small>{e(d["name_en"])}</small></h2><p>{e(d["blurb"])}</p>'
        f'<div class="nums"><b>{d["count"]}</b> 场 · <b>{d["cities"]}</b> 座城市 · <b>{d["countries"]}</b> 个国家和地区</div>'
        f'<ul data-up></ul></div></a>' for d in pub)
    hub = fill(tpl_h, TITLE=e("顶会地图 · 各学科学术会议举办地与截稿倒计时"),
               DESC=e("在世界地图上查看计算机、医学、物理、数学等学科的重要学术会议在哪个城市举办、何时截稿。计算机会议按 CCF、CORE、清华分级。"),
               NAV=nav(pub, "", "", ix), LOGO=LOGO, HOME="./" + ix, FIGS=figs, CARDS=cards, CANONICAL=canonical(args.site_url, ""),
               GEN=e(f" 数据更新于 {manifest['generated'][:10]}。"))
    with open(os.path.join(args.site, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(hub)

    if args.site_url:
        base = args.site_url.rstrip("/") + "/"
        urls = [base] + [f"{base}{d['slug']}/" for d in pub]
        with open(os.path.join(args.site, "sitemap.xml"), "w", encoding="utf-8") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                     + "".join(f"  <url><loc>{e(u)}</loc><lastmod>{manifest['generated'][:10]}</lastmod></url>\n" for u in urls)
                     + "</urlset>\n")
        with open(os.path.join(args.site, "robots.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n")

    print(f"pages: hub + {', '.join(d['slug'] for d in pub)}"
          + (f"  (not published yet, < {args.min_series} series: {', '.join(skipped)})" if skipped else ""))


if __name__ == "__main__":
    main()
