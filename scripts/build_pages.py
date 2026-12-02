#!/usr/bin/env python3
"""Render the static pages from templates/ and site/data/manifest.json.

    site/<slug>/index.html     one map page per discipline
    site/index.html            redirects to the default discipline (cs)
    site/sitemap.xml, robots.txt   only when --site-url is given

Pages are written in Chinese with the English text alongside (data-en);
site/assets/i18n.js switches between them in the browser.

A discipline is published once it has at least --min-series meeting series,
so half-researched disciplines stay off the site until they are filled in.
"""
from __future__ import annotations

import argparse
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = "cs"
SITE_DESC = "学术会议的举办城市、会期和投稿截止时间，标在一张世界地图上。学科："

# Short names for the discipline bar.
NAV_ZH = {"cs": "计算机", "medicine": "医学", "life": "生命科学", "physics": "物理与天文", "chemistry": "化学与材料",
          "math": "数学与统计", "earth": "地球与环境", "engineering": "工程技术", "econ": "经济管理", "social": "人文社科"}
NAV_EN = {"cs": "CS", "medicine": "Medicine", "life": "Life Sciences", "physics": "Physics", "chemistry": "Chemistry",
          "math": "Mathematics", "earth": "Earth Sciences", "engineering": "Engineering", "econ": "Economics",
          "social": "Social Sciences"}

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="13" fill="#0f2d4d" stroke="#3a7ec2" stroke-width="1.5"/>'
        '<path d="M3 16h26M16 3c-5 4-5 22 0 26M16 3c5 4 5 22 0 26" fill="none" stroke="#3a7ec2" stroke-width="1"/>'
        '<circle cx="21" cy="11" r="7" fill="#ff5c8a" opacity=".25"/><circle cx="21" cy="11" r="4" fill="#ff5c8a"/></svg>')

REDIRECT = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Conference Map</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Conference Map">
<meta property="og:title" content="Conference Map">
<meta property="og:description" content="{desc}">
{canonical}
{social}
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<meta http-equiv="refresh" content="0; url={target}">
<script>location.replace("{target}" + location.search + location.hash)</script>
</head>
<body><a href="{target}">Conference Map</a></body>
</html>
"""

e = html.escape


def nav(items, current, prefix, index=""):
    out = []
    for d in items:
        zh, en = NAV_ZH.get(d["slug"], d["name"]), NAV_EN.get(d["slug"], d["name_en"])
        cur = ' aria-current="page"' if d["slug"] == current else ""
        out.append(f'<a href="{prefix}{e(d["slug"])}/{index}"{cur} data-zh="{e(zh)}" data-en="{e(en)}">{e(zh)}</a>')
    return "".join(out)


def fill(tpl: str, **kw) -> str:
    for k, v in kw.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    return tpl


def canonical(site_url, path):
    return f'<link rel="canonical" href="{e(site_url.rstrip("/") + "/" + path)}">' if site_url else ""


def social(site_url, path):
    """Link preview: the picture needs an absolute URL, so it is only added when --site-url is known.
    site/assets/og.jpg is made with scripts/screenshot.mjs."""
    if not site_url:
        return ""
    base = site_url.rstrip("/") + "/"
    return (f'<meta property="og:url" content="{e(base + path)}">\n'
            f'<meta property="og:image" content="{e(base)}assets/og.jpg">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            '<meta name="twitter:card" content="summary_large_image">')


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
    pub = [d for d in manifest["disciplines"] if d["slug"] == DEFAULT or d.get("series", 0) >= args.min_series]
    skipped = [d["slug"] for d in manifest["disciplines"] if d not in pub]
    ix = "index.html" if args.explicit_index else ""
    tpl = open(os.path.join(args.templates, "discipline.html"), encoding="utf-8").read()

    for d in pub:
        name, name_en = d["name"], d["name_en"]
        what = "举办城市、会期与投稿截止时间" if d.get("deadlines") else "举办城市与会期"
        if d["slug"] == "cs":
            desc = f"{name}学术会议的{what}，可按 CCF、CORE、清华 TH-CPL 分级筛选。"
            rank_key, rank_label = "f.rank", "等级"
        else:
            desc = f"{name}领域主要学术会议的{what}。"
            rank_key, rank_label = "f.tier", "级别"
        page = fill(tpl, TITLE=e(f"{name} · Conference Map"), TITLE_EN=e(f"{name_en} · Conference Map"),
                    DESC=e(desc), SLUG=e(d["slug"]), NAME=e(name), NAME_EN=e(name_en),
                    RANK_KEY=rank_key, RANK_LABEL=rank_label, NAV=nav(pub, d["slug"], "../", ix), LOGO=LOGO,
                    HOME=f"../{DEFAULT}/{ix}", CANONICAL=canonical(args.site_url, d["slug"] + "/"),
                    SOCIAL=social(args.site_url, d["slug"] + "/"))
        os.makedirs(os.path.join(args.site, d["slug"]), exist_ok=True)
        with open(os.path.join(args.site, d["slug"], "index.html"), "w", encoding="utf-8") as fh:
            fh.write(page)

    # a discipline that fell below --min-series is taken off the site again
    for slug in skipped:
        stale = os.path.join(args.site, slug, "index.html")
        if os.path.exists(stale):
            os.remove(stale)
            if not os.listdir(os.path.dirname(stale)):
                os.rmdir(os.path.dirname(stale))

    target = f"{DEFAULT}/{ix}"
    with open(os.path.join(args.site, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(REDIRECT.format(target=target, canonical=canonical(args.site_url, f"{DEFAULT}/"),
                                 social=social(args.site_url, ""),
                                 desc=e(SITE_DESC + "、".join(NAV_ZH.get(d["slug"], d["name"]) for d in pub) + "。")))

    if args.site_url:
        base = args.site_url.rstrip("/") + "/"
        urls = [f"{base}{d['slug']}/" for d in pub]
        with open(os.path.join(args.site, "sitemap.xml"), "w", encoding="utf-8") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                     + "".join(f"  <url><loc>{e(u)}</loc><lastmod>{manifest['generated'][:10]}</lastmod></url>\n" for u in urls)
                     + "</urlset>\n")
        with open(os.path.join(args.site, "robots.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n")

    print(f"pages: {', '.join(d['slug'] for d in pub)}; / -> {target}"
          + (f"  (not published yet, < {args.min_series} series: {', '.join(skipped)})" if skipped else ""))


if __name__ == "__main__":
    main()
