#!/usr/bin/env python3
"""Check the curated meetings that check_stale.py flags, with GPT through codex-lab, and push what
it confirms on official pages.

The owner asked on 2026-12-02 for this to run by itself on GPT through the Codex CLI, signed in with
the CODEX_HOME they chose (codex-lab), and on 2026-12-02 settled on once a week. A LaunchAgent on
the owner's Mac runs it on Mondays at 09:30 in a clone of its own (see CLAUDE.md, 自动核对), so it
never touches a working copy someone is editing. Each run takes the most urgent flags from
check_stale.scan(), at most --limit (none: it stops without calling GPT), and works through them in
batches of BATCH, each batch with its own GPT session and commit:

  1. GPT gets the batch with scripts/maintain_prompt.md. It may search the web and write inside the
     clone; its shell commands have no network, so it cannot push;
  3. keeps GPT's edits only if they touch nothing but the flagged editions and series in
     disciplines/*.yml (and scripts/geo_overrides.yml), delete nothing, give every changed or new
     edition a `source`, and pass the tests and a strict build. Otherwise it throws the batch's edits
     away and goes on with the next batch;
  3. when GPT changed what an edition says (anything but `checked`), a second GPT, which has not
     seen the first one's work, opens each source and must find every new value written there for
     that edition, quoting it; the script then looks for each quote on the live page, because a
     search engine can serve an old copy. An edition that fails is put back as it was, with
     `checked` and a note;
  4. commits the batch, with both GPTs' reports as the message.

At the end it pushes what was committed (CI rebuilds and deploys) and, if a batch failed, shows a
notification.

Usage:
    python scripts/maintain.py --install      # the clone, its venv and the LaunchAgent (Mondays 09:30)
    launchctl kickstart gui/$(id -u)/io.github.xzx34.conference-map.maintain   # run it now
    python scripts/maintain.py --uninstall    # remove the LaunchAgent; the clone stays
    python scripts/maintain.py [--limit 24] [--no-push] [--model gpt-6.2-astra] [--effort high]
                                              # one run, in the clone (or --here)
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import check_stale  # noqa: E402

REPO_URL = "git@github.com:xzx34/conference-map.git"
JOB = "io.github.xzx34.conference-map.maintain"
HOME = os.path.expanduser("~")
CLONE = os.path.join(HOME, ".local", "share", "conference-map-maintain")
PLIST = os.path.join(HOME, "Library", "LaunchAgents", f"{JOB}.plist")
LOG = os.path.join(HOME, "Library", "Logs", "conference-map-maintain.log")
CODEX_HOME = os.environ.get("CONFMAP_CODEX_HOME", os.path.join(HOME, ".codex-lab"))
BATCH = 8           # flags per GPT session


def log(msg: str):
    print(f"[{dt.datetime.now():%Y-%m-%d %H:%M}] {msg}", flush=True)


def notify(msg: str):
    script = f"display notification {json.dumps(msg, ensure_ascii=False)} with title \"Conference Map\""
    subprocess.run(["osascript", "-e", script], capture_output=True)


def fail(msg: str):
    log(f"FAILED: {msg}")
    notify(f"自动核对没有完成：{msg[:100]}（日志：~/Library/Logs/conference-map-maintain.log）")
    sys.exit(1)


class BatchFailed(Exception):
    """A batch went wrong. Its edits are thrown away and the run goes on with the next batch."""


def drop(msg: str):
    discard()
    raise BatchFailed(msg)


def git(*args: str, check: bool = True) -> str:
    p = subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True)
    if check and p.returncode:
        fail(f"git {args[0]}：{(p.stderr or p.stdout).strip()[-300:]}")
    return p.stdout.strip()


def discard():
    """Throw away GPT's edits. The tree was clean when the run began, and run() works only in the
    maintenance clone (unless --here), so nobody else's work is lost."""
    git("reset", "-q", "--hard", "HEAD")
    git("clean", "-fdq")


# --------------------------------------------------------------------------
# What GPT may change
# --------------------------------------------------------------------------

def parse(text: str):
    doc = yaml.safe_load(text) or {}
    series = {}
    for s in doc.get("series") or []:
        confs = {str(c.get("id") or c.get("year")): c for c in s.get("confs") or []}
        series[s.get("title")] = ({k: v for k, v in s.items() if k != "confs"}, confs)
    return doc.get("discipline"), series


def edited_files() -> tuple[list[str], list[str]]:
    """(changed disciplines/*.yml files, problems with any other change in the tree)"""
    changed, out = [], []
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                            cwd=ROOT, text=True, capture_output=True).stdout  # unstripped: " M path"
    for line in status.splitlines():
        code, path = line[:2], line[3:]
        if code.strip() != "M":
            out.append(f"新增或删除了文件：{path}")
        elif path == "scripts/geo_overrides.yml":
            pass
        elif path.startswith("disciplines/") and path.endswith(".yml") and path.count("/") == 1:
            changed.append(path)
        else:
            out.append(f"改了不该改的文件：{path}")
    return changed, out


def problems_with_edits(flags: list[dict]) -> list[str]:
    eds = {(x["file"], str(x["id"])) for x in flags if x["id"]}
    titles = {(x["file"], x["series"]) for x in flags}
    changed, out = edited_files()
    for path in changed:
        disc0, before = parse(git("show", f"HEAD:{path}"))
        try:
            disc1, after = parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
        except yaml.YAMLError as err:
            out.append(f"{path} 不是合法的 YAML：{str(err)[:200]}")
            continue
        if disc0 != disc1:
            out.append(f"{path}：改了学科信息")
        out += [f"{path}：删掉了系列 {t}" for t in before if t not in after]
        for title, (fields, confs) in after.items():
            if title not in before:
                out.append(f"{path}：新增了系列 {title}")
                continue
            fields0, confs0 = before[title]
            listed = (path, title) in titles
            if fields != fields0 and not listed:
                out.append(f"{path}：改了清单外的系列 {title}")
            elif any(fields.get(k) != fields0.get(k) for k in set(fields) | set(fields0) if k != "checked"):
                out.append(f"{path}：改了系列 {title} 的信息（系列上只能写 checked）")
            out += [f"{path}：删掉了 {key}" for key in confs0 if key not in confs]
            for key, c in confs.items():
                old = confs0.get(key)
                if old == c:
                    continue
                if old is not None and (path, key) not in eds:
                    out.append(f"{path}：改了清单外的 {key}")
                if old is None and not listed:
                    out.append(f"{path}：在清单外的系列 {title} 里新增了 {key}")
                same = {k: v for k, v in c.items() if k != "checked"} == {k: v for k, v in (old or {}).items() if k != "checked"}
                if not same and not str(c.get("source") or "").startswith(("https://", "http://")):
                    out.append(f"{path}：{key} 改了内容，但没有官方来源（source）")
    return out


def failed_check() -> str | None:
    with tempfile.TemporaryDirectory() as tmp:
        for cmd in ([sys.executable, "scripts/test_build.py"],
                    [sys.executable, "scripts/build_data.py", "--src", os.path.join(tmp, "none"),
                     "--out", tmp, "--strict"]):
            p = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
            if p.returncode:
                return f"{os.path.basename(cmd[1])} 没通过：{(p.stdout + p.stderr).strip()[-400:]}"
    return None


# --------------------------------------------------------------------------
# GPT
# --------------------------------------------------------------------------

def codex_ready():
    codex = shutil.which("codex")
    if not codex:
        fail("找不到 codex 命令")
    status = subprocess.run([codex, "login", "status"], env=dict(os.environ, CODEX_HOME=CODEX_HOME),
                            text=True, capture_output=True, stdin=subprocess.DEVNULL)
    if "Logged in" not in status.stdout + status.stderr:
        fail("codex-lab 没有登录，请运行 codex-lab login")


def codex_run(prompt: str, args, sandbox: str, schema: dict | None = None) -> tuple[str | None, str | None]:
    """Run GPT once through the Codex CLI, with web search. Returns (last message, None) or (None, error)."""
    codex = shutil.which("codex")
    env = dict(os.environ, CODEX_HOME=CODEX_HOME)
    with tempfile.TemporaryDirectory() as tmp:
        last = os.path.join(tmp, "last.md")
        cmd = [codex, "--search", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
               "-s", sandbox, "-C", ROOT, "-m", args.model, "-c", f'model_reasoning_effort="{args.effort}"',
               "--color", "never", "-o", last]
        if schema:
            with open(os.path.join(tmp, "schema.json"), "w") as fh:
                json.dump(schema, fh)
            cmd += ["--output-schema", os.path.join(tmp, "schema.json")]
        try:
            p = subprocess.run(cmd + ["-"], cwd=ROOT, env=env, input=prompt, text=True, capture_output=True,
                               timeout=args.timeout)
        except subprocess.TimeoutExpired:
            return None, f"超过 {args.timeout // 60} 分钟没有完成"
        reply = open(last, encoding="utf-8").read().strip() if os.path.exists(last) else ""
    tokens = re.search(r"tokens used\D*([\d,]+)", p.stdout + p.stderr, flags=re.I)
    log(f"GPT（{sandbox}）结束，退出码 {p.returncode}" + (f"，用了 {tokens.group(1)} tokens" if tokens else ""))
    if p.returncode or not reply:
        return None, f"退出码 {p.returncode}：{(p.stderr or p.stdout).strip()[-300:]}"
    return reply, None


def content_changes() -> list[dict]:
    """Editions GPT added, or changed in anything but `checked`."""
    out = []
    strip = lambda d: {k: v for k, v in (d or {}).items() if k != "checked"}
    for path in edited_files()[0]:
        _, before = parse(git("show", f"HEAD:{path}"))
        _, after = parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
        for title, (_, confs) in after.items():
            confs0 = before.get(title, ({}, {}))[1]
            for key, c in confs.items():
                if strip(c) != strip(confs0.get(key)):
                    out.append({"file": path, "id": key, "series": title, "before": confs0.get(key), "after": c,
                                "ref": f"{os.path.basename(path)}#{key}"})
    return out


VERDICTS = {
    "type": "object", "additionalProperties": False, "required": ["results"],
    "properties": {"results": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["id", "confirmed", "evidence", "quotes"],
        "properties": {
            "id": {"type": "string"}, "confirmed": {"type": "boolean"}, "evidence": {"type": "string"},
            "quotes": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["url", "text"],
                "properties": {"url": {"type": "string"}, "text": {"type": "string"}}}}}}}},
}


def verify(changes: list[dict], today: str, args) -> dict[str, dict]:
    """A second GPT, which has not seen the first one's work, opens the sources and confirms each change."""
    show = lambda d: yaml.safe_dump(d, allow_unicode=True, sort_keys=False).strip() if d else "（这一届是新加的）"
    blocks = [f"### {i}. `{c['ref']}`（{c['series']}）\n\n修改前：\n\n```yaml\n{show(c['before'])}\n```\n\n"
              f"修改后：\n\n```yaml\n{show(c['after'])}\n```" for i, c in enumerate(changes, 1)]
    prompt = open(os.path.join(HERE, "maintain_verify_prompt.md"), encoding="utf-8").read()
    prompt = prompt.replace("{today}", today).replace("{changes}", "\n\n".join(blocks))
    reply, err = codex_run(prompt, args, "read-only", VERDICTS)
    if err:
        drop(f"复核没有完成，这一批的改动已撤销：{err}")
    try:
        return {r["id"]: r for r in json.loads(reply)["results"]}
    except (ValueError, KeyError, TypeError):
        drop("复核的回复不合格式，这一批的改动已撤销")


def plain(text: str) -> str:
    """Visible text of an HTML page (or of a quote), lower-cased, with quotes, dashes and spaces unified."""
    text = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = text.translate(str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-",
                                         "\u2014": "-", "\u2212": "-", "\u00a0": " ", "\u2009": " ", "\u202f": " "}))
    return " ".join(text.split()).lower()


def live_text(url: str) -> tuple[str | None, str]:
    """(the page's text as it is now, "") or (None, why it cannot be read here: a PDF, an error, a site
    that turns scripts away, a page drawn by scripts). Bot checks are never worked around."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) conference-map-check",
                                                   "Accept": "text/html,text/plain;q=0.9"})
        with urllib.request.urlopen(req, timeout=30) as r:
            kind = r.headers.get("Content-Type", "")
            if "html" not in kind and "text/plain" not in kind:
                return None, kind.split(";")[0] or "not a web page"
            text = plain(r.read(4_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace"))
    except Exception as err:  # noqa: BLE001 - any failure only means "cannot check here"
        return None, f"HTTP {err.code}" if hasattr(err, "code") else type(err).__name__
    return (text, "") if len(text) > 500 else (None, "page drawn by scripts")


def on_live_pages(verdict: dict) -> tuple[bool, str]:
    """Look for each quote of a confirmed change on the live page. Search engines can serve an old copy
    of a page (the first trial run met one), so a quote that the live page no longer carries fails."""
    squash = lambda t: re.sub(r"[\W_]+", "", t)  # letters and digits only: markup splits "2026, at" into "2026 , at"
    notes = []
    for q in verdict.get("quotes") or []:
        parts = [squash(plain(p)) for p in re.split(r"\.\.\.|\u2026", q["text"])]
        parts = [p for p in parts if len(p) >= 20]
        if not parts:
            return False, f"the quote from {q['url']} is too short to check"
        page, why = live_text(q["url"])
        if page is None:
            notes.append(f"script could not read {q['url']} ({why})")
        elif any(p not in squash(page) for p in parts):
            return False, f"the quoted text is not on the live page {q['url']}"
    if not verdict.get("quotes"):
        return False, "no quote was given"
    return True, "; ".join(notes)


def unit(lines: list[str], key: str):
    """(start, end, indent) of the edition whose id is `key`, with the comment lines right above it."""
    for i, ln in enumerate(lines):
        if ln.strip() not in (f"id: {key}", f"- id: {key}"):
            continue
        s = i if ln.lstrip().startswith("- ") else i - 1
        if s < 0 or not lines[s].lstrip().startswith("- "):
            continue
        ind = len(lines[s]) - len(lines[s].lstrip())
        e = s + 1
        while e < len(lines) and lines[e].strip() and len(lines[e]) - len(lines[e].lstrip()) > ind:
            e += 1
        while s > 0 and lines[s - 1].lstrip().startswith("#") and len(lines[s - 1]) - len(lines[s - 1].lstrip()) == ind:
            s -= 1
        return s, e, ind
    return None


def undo(change: dict, why: str, today: str) -> bool:
    """Put one edition back as it was (a new one goes away), keep `checked`, and leave a note."""
    path = os.path.join(ROOT, change["file"])
    cur = open(path, encoding="utf-8").read().split("\n")
    here = unit(cur, change["id"])
    if not here:
        return False
    s, e, ind = here
    why = " ".join(why.split())[:200]
    lines = [" " * ind + f"# {today}: a change proposed by GPT was not confirmed on its source, so it was not made: {why}"]
    head = git("show", f"HEAD:{change['file']}").split("\n")
    was = unit(head, change["id"])
    if was:
        old = [ln for ln in head[was[0]:was[1]] if not ln.strip().startswith("checked:")]
        k = next(j for j, ln in enumerate(old) if ln.strip() in (f"id: {change['id']}", f"- id: {change['id']}"))
        pad = len(old[k]) - len(old[k].lstrip()) + (2 if old[k].lstrip().startswith("- ") else 0)
        lines += old[:k + 1] + [" " * pad + f"checked: {today}"] + old[k + 1:]
    cur[s:e] = lines
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(cur))
    return True


# --------------------------------------------------------------------------
# One run
# --------------------------------------------------------------------------

def check_batch(flags: list[dict], today: dt.date, args):
    """One GPT session over one batch of flags, then the checks, then one commit. Raises BatchFailed."""
    log(f"交给 GPT 核对 {len(flags)} 条：" + "；".join(f"{x['series']} {x['year'] or ''}".strip() for x in flags))
    listing = "\n".join(f"{i}. 【{check_stale.KINDS[x['kind']]}】{x['text']}" for i, x in enumerate(flags, 1))
    prompt = open(os.path.join(HERE, "maintain_prompt.md"), encoding="utf-8").read()
    reply, err = codex_run(prompt.replace("{today}", today.isoformat()).replace("{items}", listing), args, "workspace-write")
    if err:
        drop(f"GPT 没有完成核对：{err}")
    log("GPT 的报告：\n" + reply)

    def check(stage: str):
        problems = problems_with_edits(flags)
        if not problems:
            err = failed_check()
            problems = [err] if err else []
        if problems:
            drop(f"{stage}的改动没有通过检查，已撤销：" + "；".join(problems)[:600])

    check("GPT ")
    if not git("status", "--porcelain"):
        drop("GPT 没有改动任何文件，连 checked 也没写")

    confirmed, undone = [], []
    changes = content_changes()
    if changes:
        log(f"交给第二个 GPT 复核 {len(changes)} 处改动")
        verdicts = verify(changes, today.isoformat(), args)
        for c in changes:
            v = verdicts.get(c["ref"]) or {"confirmed": False, "evidence": "the check gave no verdict"}
            why = " ".join(v["evidence"].split())
            if v["confirmed"]:
                ok, note = on_live_pages(v)
                if ok:
                    confirmed.append(f"- {c['ref']}: {why[:300]}" + (f" ({note})" if note else ""))
                    continue
                why = f"{note}. The checker had said: {why}"
            if undo(c, why, today.isoformat()):
                undone.append(f"- {c['ref']}: {why[:300]}")
            else:
                drop(f"复核没通过的 {c['ref']} 没能撤回，这一批的改动已撤销")
        if undone:
            log("复核没通过、已撤回：\n" + "\n".join(undone))
            check("撤回后")

    left = {(x["file"], x["series"], x["id"]) for x in check_stale.scan(os.path.join(ROOT, "disciplines"), today)[0]}
    pending = [f"{x['series']} {x['year'] or ''}".strip() for x in flags if (x["file"], x["series"], x["id"]) in left]
    message = f"data: GPT checked {len(flags)} curated meetings on official pages\n\n{reply}\n"
    if confirmed:
        message += "\n第二个 GPT 复核通过（附原文）：\n" + "\n".join(confirmed) + "\n"
    if undone:
        message += "\n第二个 GPT 复核没通过，没有采用：\n" + "\n".join(undone) + "\n"
    if pending:
        message += "\n还没核对完（下次再核对）：" + "；".join(pending) + "\n"
    git("add", "disciplines", "scripts/geo_overrides.yml")
    p = subprocess.run(["git", "commit", "-q", "-F", "-"], cwd=ROOT, input=message, text=True, capture_output=True)
    if p.returncode:
        drop(f"git commit：{(p.stderr or p.stdout).strip()[-300:]}")
    log(f"已提交 {git('rev-parse', '--short', 'HEAD')}")


def run(args):
    if os.path.realpath(ROOT) != os.path.realpath(CLONE) and not args.here:
        sys.exit(f"this runs in the maintenance clone ({CLONE}): launchctl kickstart gui/{os.getuid()}/{JOB}\n"
                 "or pass --here to run in this checkout, which nobody may edit until the run ends")
    os.chdir(ROOT)
    if git("status", "--porcelain"):
        fail(f"{ROOT} 有未提交的改动，这次不运行")
    git("pull", "-q", "--rebase", "origin", "main")
    today = dt.date.today()
    flags = check_stale.scan(os.path.join(ROOT, "disciplines"), today)[0][:args.limit]
    if not flags:
        log("没有要核对的条目")
        return
    codex_ready()
    log(f"这次核对 {len(flags)} 条，每批 {BATCH} 条")
    done, failures = 0, []
    for start in range(0, len(flags), BATCH):
        try:
            check_batch(flags[start:start + BATCH], today, args)
            done += 1
        except BatchFailed as err:
            log(f"第 {start // BATCH + 1} 批没有完成：{err}")
            failures.append(str(err))
    if done and args.no_push:
        log("--no-push：没有推送")
    elif done:
        git("pull", "-q", "--rebase", "origin", "main")
        git("push", "-q", "origin", "HEAD:main")
        log(f"已推送 {done} 批")
    if failures:
        fail(f"{len(failures)} 批没有完成：" + "；".join(failures)[:200])


# --------------------------------------------------------------------------
# The LaunchAgent
# --------------------------------------------------------------------------

def install():
    if not os.path.isdir(os.path.join(CLONE, ".git")):
        subprocess.run(["git", "clone", "-q", REPO_URL, CLONE], check=True)
    if not os.path.exists(os.path.join(CLONE, ".venv", "bin", "python")):
        subprocess.run([sys.executable, "-m", "venv", os.path.join(CLONE, ".venv")], check=True)
    subprocess.run([os.path.join(CLONE, ".venv", "bin", "pip"), "install", "-q", "--disable-pip-version-check",
                    "-r", os.path.join(CLONE, "requirements.txt")], check=True)
    dirs = [os.path.dirname(shutil.which(x) or "") for x in ("git", "codex")] + ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    # Every run starts from origin/main, so a run that died half-way leaves nothing behind, and an
    # updated maintain.py or requirements.txt takes effect at the next run.
    shell = ('cd "$CLONE" && git fetch -q origin && git reset -q --hard origin/main && git clean -fdq'
             ' && .venv/bin/pip install -q --disable-pip-version-check -r requirements.txt'
             ' && exec .venv/bin/python scripts/maintain.py')
    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(PLIST, "wb") as fh:
        plistlib.dump({
            "Label": JOB,
            "ProgramArguments": ["/bin/sh", "-c", shell],
            "EnvironmentVariables": {"PATH": ":".join(dict.fromkeys(d for d in dirs if d)), "CLONE": CLONE},
            "StartCalendarInterval": {"Weekday": 1, "Hour": 9, "Minute": 30},  # Mondays; after sleep, on waking
            "StandardOutPath": LOG,
            "StandardErrorPath": LOG,
            "ProcessType": "Background",
        }, fh)
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", domain, PLIST], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", domain, PLIST], check=True)
    print(f"installed {JOB}: Mondays at 09:30, clone {CLONE}, log {LOG}")
    print(f"run it now: launchctl kickstart {domain}/{JOB}")


def uninstall():
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", PLIST], capture_output=True)
    if os.path.exists(PLIST):
        os.remove(PLIST)
    print(f"removed {JOB}; the clone stays at {CLONE}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=24, help=f"most flags checked in one run, {BATCH} per GPT session")
    ap.add_argument("--model", default="gpt-6.2-astra")
    ap.add_argument("--effort", default="high")
    ap.add_argument("--timeout", type=int, default=2700, help="seconds GPT may take")
    ap.add_argument("--no-push", action="store_true", help="commit but do not push")
    ap.add_argument("--here", action="store_true", help="run in this checkout instead of the maintenance clone")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    args = ap.parse_args()
    if args.install:
        install()
    elif args.uninstall:
        uninstall()
    else:
        run(args)


if __name__ == "__main__":
    main()
