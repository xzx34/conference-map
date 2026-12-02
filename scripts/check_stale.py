#!/usr/bin/env python3
"""Find curated meetings (disciplines/*.yml) whose information needs a human update.

Flags
  * next edition missing - the latest listed edition has ended (or ends within
                           --horizon days) and no later edition is listed
  * still TBD            - an upcoming edition whose date or place is still "TBD"
  * thin discipline      - fewer than --min-series series (not published yet)

Without options it prints a Markdown report. With --github-issue it keeps one
open issue (label `data-update`) in sync through the `gh` CLI, and closes it
when nothing is left. GitHub failures only print a warning, so the daily build
never breaks because of this step.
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


def end_of(c) -> dt.date:
    start, end = parse_event_dates(str(c.get("date") or ""), int(c.get("year") or 0))
    if end or start:
        return dt.date.fromisoformat(end or start)
    return dt.date(int(c.get("year") or 1970), 12, 31)


def is_tbd(v) -> bool:
    return str(v or "").strip().upper() in ("", "TBD", "TBA", "TBC")


def scan(curated: str, today: dt.date, horizon: int, min_series: int):
    missing, tbd, thin = [], [], []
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
            last = max(confs, key=lambda c: (int(c.get("year") or 0), end_of(c)))
            if end_of(last) <= today + dt.timedelta(days=horizon):
                missing.append(f"- **{s.get('title')}**（{name}，`{rel}`）：最新一届是 {last.get('year')} 年"
                               f"（{last.get('date')}），已结束或将在 {horizon} 天内结束，请补充下一届的日期和地点")
            for c in confs:
                # only editions due within about a year: an announced ICM 2030 has no date yet, and that is fine
                soon = int(c.get("year") or 0) <= today.year + 1
                if soon and end_of(c) >= today and (is_tbd(c.get("date")) or is_tbd(c.get("place"))):
                    what = "、".join(x for x, v in (("日期", c.get("date")), ("地点", c.get("place"))) if is_tbd(v))
                    tbd.append(f"- **{s.get('title')} {c.get('year')}**（{name}，`{rel}`）：{what}待定，请确认官方是否已公布")
    return missing, tbd, thin


def report(missing, tbd, thin, today) -> str:
    parts = [f"由 `scripts/check_stale.py` 于 {today.isoformat()} 自动生成。修改对应的 `disciplines/*.yml` 后，"
             "这里会在下一次每日构建时自动更新；全部处理完后 issue 会自动关闭。\n"
             "格式说明见 `disciplines/SCHEMA.md`。每一届都请附上官方来源（`source`）。"]
    if missing:
        parts.append(f"### 需要补充下一届（{len(missing)}）\n" + "\n".join(missing))
    if tbd:
        parts.append(f"### 日期或地点仍为 TBD（{len(tbd)}）\n" + "\n".join(tbd))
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
    missing, tbd, thin = scan(args.curated, today, args.horizon, args.min_series)
    n = len(missing) + len(tbd) + len(thin)
    body = report(missing, tbd, thin, today) if n else None
    print(body or "nothing to update")
    if args.github_issue:
        sync_issue(body)


if __name__ == "__main__":
    main()
