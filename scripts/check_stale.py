#!/usr/bin/env python3
"""Find curated meetings (disciplines/*.yml) whose information needs checking on official pages.

Flags, most urgent first
  * deadline near        - a listed deadline falls within a week either way: look for an extension.
                           A week each side, because the GPT check (maintain.py) runs weekly: every
                           deadline is looked at once in the week before it and once in the week after
  * still TBD            - an edition due within about a year whose date or place is still "TBD"
  * next edition missing - the latest listed edition has ended (or ends within --horizon days)
                           and no later edition is listed
  * no deadline listed   - an edition starting in 1 to 12 months lists no deadline: look for its
                           call for abstracts or papers
  * thin discipline      - fewer than --min-series series (not published yet)

An edition (or, for a missing next edition, a series) that was checked on its official pages
carries `checked: YYYY-MM-DD`. It is flagged again after RECHECK_DAYS, or NEAR_RECHECK_DAYS when a
deadline is near.

Without options it prints a Markdown report. With --github-issue it keeps one open issue (label
`data-update`) in sync through the `gh` CLI, and closes it when nothing is left. GitHub failures
only print a warning, so the daily build never breaks because of this step. scripts/maintain.py
imports scan() to pick what GPT checks.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import os
import subprocess
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import parse_event_dates  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABEL = "data-update"
TITLE = "需要更新的会议信息（自动生成）"
RECHECK_DAYS = 30
NEAR_RECHECK_DAYS = 2
NEAR_BEFORE, NEAR_AFTER = 7, 7       # "deadline near": from 7 days ahead to 7 days past
CALL_FROM, CALL_TO = 30, 365         # "no deadline listed": editions starting in this many days

# kind -> heading in the issue; also the order in which maintain.py takes them
KINDS = {
    "near": "截稿前后，查有没有延期",
    "tbd": "日期或地点仍为 TBD",
    "next": "需要补充下一届",
    "call": "还没列截稿时间",
}


def span(c) -> tuple[dt.date | None, dt.date | None]:
    start, end = parse_event_dates(str(c.get("date") or ""), int(c.get("year") or 0))
    return (dt.date.fromisoformat(start) if start else None,
            dt.date.fromisoformat(end or start) if (end or start) else None)


def end_of(c) -> dt.date:
    return span(c)[1] or dt.date(int(c.get("year") or 1970), 12, 31)


def is_tbd(v) -> bool:
    return str(v or "").strip().upper() in ("", "TBD", "TBA", "TBC")


def deadlines(c) -> list[dt.date]:
    out = []
    for t in c.get("timeline") or []:
        for k in ("deadline", "abstract_deadline"):
            try:
                out.append(dt.date.fromisoformat(str(t.get(k) or "")[:10]))
            except ValueError:
                pass
    return out


def checked_within(x: dict, today: dt.date, days: int) -> bool:
    v = x.get("checked")
    if isinstance(v, str):
        try:
            v = dt.date.fromisoformat(v)
        except ValueError:
            return False
    if isinstance(v, dt.datetime):
        v = v.date()
    return isinstance(v, dt.date) and (today - v).days < days


def scan(curated: str, today: dt.date, horizon: int = 45, min_series: int = 5):
    """Return (items, thin). Each item is a dict: kind, file, discipline, series, year, id, sort, text."""
    items, thin = [], []
    for path in sorted(glob.glob(os.path.join(curated, "*.yml"))):
        doc = yaml.safe_load(open(path, encoding="utf-8")) or {}
        name = (doc.get("discipline") or {}).get("name", os.path.basename(path))
        rel = os.path.relpath(path, ROOT)
        series = doc.get("series") or []
        # counted as the site counts them: series with an edition this year or later
        live = [s for s in series if any(int(c.get("year") or 0) >= today.year for c in s.get("confs") or [])]
        if len(live) < min_series:
            thin.append(f"- **{name}**（`{rel}`）有 {len(live)} 个会议系列，少于 {min_series} 个，暂不发布")
        for s in series:
            confs = s.get("confs") or []
            if not confs:
                continue
            title = s.get("title")

            def add(kind, c, sort, text):
                items.append({"kind": kind, "file": rel, "discipline": name, "series": title,
                              "year": c.get("year") if c else None, "id": c.get("id") if c else None,
                              "sort": sort.isoformat(), "text": text})

            last = max(confs, key=lambda c: (int(c.get("year") or 0), end_of(c)))
            if end_of(last) <= today + dt.timedelta(days=horizon) and not checked_within(s, today, RECHECK_DAYS):
                add("next", None, end_of(last),
                    f"**{title}**（{name}，`{rel}`）：最新一届是 {last.get('year')} 年（{last.get('date')}），"
                    f"已结束或将在 {horizon} 天内结束，请补充下一届的日期和地点")
            for c in confs:
                if end_of(c) < today:
                    continue
                start = span(c)[0]
                label = f"**{title} {c.get('year')}**（{name}，`{rel}`，`{c.get('id')}`）"
                near = [d for d in deadlines(c)
                        if today - dt.timedelta(days=NEAR_AFTER) <= d <= today + dt.timedelta(days=NEAR_BEFORE)]
                if near and not checked_within(c, today, NEAR_RECHECK_DAYS):
                    add("near", c, min(near), f"{label}：截止时间 {min(near).isoformat()}，请看官方有没有延期")
                    continue
                if checked_within(c, today, RECHECK_DAYS):
                    continue
                # only editions due within about a year: an announced ICM 2030 has no date yet, and that is fine
                if int(c.get("year") or 0) <= today.year + 1 and (is_tbd(c.get("date")) or is_tbd(c.get("place"))):
                    what = "、".join(x for x, v in (("日期", c.get("date")), ("地点", c.get("place"))) if is_tbd(v))
                    add("tbd", c, start or end_of(c), f"{label}：{what}待定，请确认官方是否已公布")
                elif (start and today + dt.timedelta(days=CALL_FROM) < start <= today + dt.timedelta(days=CALL_TO)
                      and not deadlines(c)):
                    add("call", c, start, f"{label}：{start.isoformat()} 开幕，还没列截稿时间，请看官方是否已公布征稿")
    items.sort(key=lambda x: (list(KINDS).index(x["kind"]), x["sort"]))
    return items, thin


def report(items, thin, today) -> str:
    parts = [f"由 `scripts/check_stale.py` 于 {today.isoformat()} 自动生成。修改对应的 `disciplines/*.yml` 后，"
             "这里会在下一次构建时自动更新；全部处理完后 issue 会自动关闭。\n"
             "格式说明见 `disciplines/SCHEMA.md`。每一届都请附上官方来源（`source`）。"
             f"核对过、官方还没公布的，在那一届（缺下一届的写在系列上）加 `checked: {today.isoformat()}`，"
             f"{RECHECK_DAYS} 天内不再列出；截稿前后的条目 {NEAR_RECHECK_DAYS} 天后再列出。"]
    for kind, heading in KINDS.items():
        lines = [f"- {x['text']}" for x in items if x["kind"] == kind]
        if lines:
            parts.append(f"### {heading}（{len(lines)}）\n" + "\n".join(lines))
    if thin:
        parts.append(f"### 待完善的学科（{len(thin)}）\n" + "\n".join(thin))
    return "\n\n".join(parts) + "\n"


def gh(*args, stdin=None):
    return subprocess.run(["gh", *args], input=stdin, text=True, capture_output=True, check=True).stdout.strip()


def sync_issue(body: str | None):
    try:
        gh("label", "create", LABEL, "--color", "ff5c8a", "--description", "会议数据需要人工更新", "--force")
        found = gh("issue", "list", "--label", LABEL, "--state", "open", "--json", "number", "--jq", ".[0].number")
        if body:
            if found:
                gh("issue", "edit", found, "--body-file", "-", stdin=body)
                print(f"updated issue #{found}")
            else:
                print(gh("issue", "create", "--title", TITLE, "--label", LABEL, "--body-file", "-", stdin=body))
        elif found:
            gh("issue", "close", found, "--comment", "所有会议信息都已是最新，自动关闭。")
            print(f"closed issue #{found}")
    except (subprocess.CalledProcessError, FileNotFoundError) as err:
        detail = getattr(err, "stderr", "") or str(err)
        print(f"::warning title=check_stale::could not sync the GitHub issue: {detail.strip()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--curated", default=os.path.join(ROOT, "disciplines"))
    ap.add_argument("--horizon", type=int, default=45, help="flag series whose last edition ends within N days")
    ap.add_argument("--min-series", type=int, default=5)
    ap.add_argument("--github-issue", action="store_true", help="create/update/close the tracking issue via gh")
    args = ap.parse_args()

    today = dt.date.today()
    items, thin = scan(args.curated, today, args.horizon, args.min_series)
    body = report(items, thin, today) if items or thin else None
    print(body or "nothing to update")
    if args.github_issue:
        sync_issue(body)


if __name__ == "__main__":
    main()
