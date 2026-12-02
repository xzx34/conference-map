#!/usr/bin/env python3
"""Check the curated meetings that check_stale.py flags, with GPT through codex-lab, and push what
it confirms on official pages.

The owner asked on 2026-12-02 for this to run by itself on GPT through the Codex CLI, signed in with
the CODEX_HOME they chose (codex-lab). A LaunchAgent on the owner's Mac runs it once a day in a
clone of its own (see CLAUDE.md, 自动核对), so it never touches a working copy someone is editing.
Each run:

  1. takes the most urgent flags from check_stale.scan(), at most --limit; with none it stops
     without calling GPT;
  2. hands them to GPT with scripts/maintain_prompt.md. GPT may search the web and write inside the
     clone; its shell commands have no network, so it cannot push;
  3. keeps GPT's edits only if they touch nothing but the flagged editions and series in
     disciplines/*.yml (and scripts/geo_overrides.yml), delete nothing, give every changed or new
     edition a `source`, and pass the tests and a strict build. Otherwise it throws them away and
     shows a notification;
  4. commits, with GPT's report as the message, and pushes to main. CI rebuilds and deploys.

Usage:
    python scripts/maintain.py --install      # the clone, its venv and the LaunchAgent (daily 09:30)
    launchctl kickstart gui/$(id -u)/io.github.xzx34.conference-map.maintain   # run it now
    python scripts/maintain.py --uninstall    # remove the LaunchAgent; the clone stays
    python scripts/maintain.py [--limit 8] [--no-push] [--model gpt-6.2-astra] [--effort high]
                                              # one run, in the clone (or --here)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile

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


def log(msg: str):
    print(f"[{dt.datetime.now():%Y-%m-%d %H:%M}] {msg}", flush=True)


def notify(msg: str):
    script = f"display notification {json.dumps(msg, ensure_ascii=False)} with title \"Conference Map\""
    subprocess.run(["osascript", "-e", script], capture_output=True)


def fail(msg: str):
    log(f"FAILED: {msg}")
    notify(f"自动核对没有完成：{msg[:100]}（日志：~/Library/Logs/conference-map-maintain.log）")
    sys.exit(1)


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


def problems_with_edits(flags: list[dict]) -> list[str]:
    eds = {(x["file"], str(x["id"])) for x in flags if x["id"]}
    titles = {(x["file"], x["series"]) for x in flags}
    out, changed = [], []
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
# One run
# --------------------------------------------------------------------------

def ask_gpt(flags: list[dict], today: str, args) -> str:
    codex = shutil.which("codex")
    if not codex:
        fail("找不到 codex 命令")
    env = dict(os.environ, CODEX_HOME=CODEX_HOME)
    status = subprocess.run([codex, "login", "status"], env=env, text=True, capture_output=True, stdin=subprocess.DEVNULL)
    if "Logged in" not in status.stdout + status.stderr:
        fail("codex-lab 没有登录，请运行 codex-lab login")
    listing = "\n".join(f"{i}. 【{check_stale.KINDS[x['kind']]}】{x['text']}" for i, x in enumerate(flags, 1))
    prompt = open(os.path.join(HERE, "maintain_prompt.md"), encoding="utf-8").read()
    prompt = prompt.replace("{today}", today).replace("{items}", listing)
    fd, last = tempfile.mkstemp(suffix=".md")
    os.close(fd)
    cmd = [codex, "--search", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
           "-s", "workspace-write", "-C", ROOT, "-m", args.model, "-c", f'model_reasoning_effort="{args.effort}"',
           "--color", "never", "-o", last, "-"]
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=env, input=prompt, text=True, capture_output=True, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        discard()
        fail(f"GPT 超过 {args.timeout // 60} 分钟没有完成")
    reply = open(last, encoding="utf-8").read().strip() if os.path.exists(last) else ""
    os.unlink(last)
    tail = [ln for ln in (p.stdout + "\n" + p.stderr).splitlines() if "tokens used" in ln.lower()]
    log(f"GPT 结束，退出码 {p.returncode}；{tail[-1].strip() if tail else ''}")
    if p.returncode or not reply:
        discard()
        fail(f"GPT 没有正常结束（退出码 {p.returncode}）：{(p.stderr or p.stdout).strip()[-300:]}")
    return reply


def run(args):
    if os.path.realpath(ROOT) != os.path.realpath(CLONE) and not args.here:
        sys.exit(f"this runs in the maintenance clone ({CLONE}): launchctl kickstart gui/{os.getuid()}/{JOB}\n"
                 "or pass --here to run in this checkout, which nobody may edit until the run ends")
    os.chdir(ROOT)
    if git("status", "--porcelain"):
        fail(f"{ROOT} 有未提交的改动，这次不运行")
    git("pull", "-q", "--rebase", "origin", "main")
    today = dt.date.today()
    flags, _ = check_stale.scan(os.path.join(ROOT, "disciplines"), today)
    if not flags:
        log("没有要核对的条目")
        return
    flags = flags[:args.limit]
    log(f"交给 GPT 核对 {len(flags)} 条：" + "；".join(f"{x['series']} {x['year'] or ''}".strip() for x in flags))
    reply = ask_gpt(flags, today.isoformat(), args)

    problems = problems_with_edits(flags)
    if not problems:
        err = failed_check()
        problems = [err] if err else []
    if problems:
        discard()
        log("GPT 的回复：\n" + reply)
        fail("改动没有通过检查，已全部撤销：" + "；".join(problems)[:600])
    if not git("status", "--porcelain"):
        log("GPT 的回复：\n" + reply)
        fail("GPT 没有改动任何文件，连 checked 也没写")

    left = {(x["file"], x["series"], x["id"]) for x in check_stale.scan(os.path.join(ROOT, "disciplines"), today)[0]}
    undone = [f"{x['series']} {x['year'] or ''}".strip() for x in flags if (x["file"], x["series"], x["id"]) in left]
    message = f"data: GPT checked {len(flags)} curated meetings on official pages\n\n{reply}\n"
    if undone:
        message += "\n还没核对完（明天再核对）：" + "；".join(undone) + "\n"
    git("add", "disciplines", "scripts/geo_overrides.yml")
    p = subprocess.run(["git", "commit", "-q", "-F", "-"], cwd=ROOT, input=message, text=True, capture_output=True)
    if p.returncode:
        fail(f"git commit：{(p.stderr or p.stdout).strip()[-300:]}")
    log(f"已提交 {git('rev-parse', '--short', 'HEAD')}：\n{reply}")
    if args.no_push:
        log("--no-push：没有推送")
        return
    git("pull", "-q", "--rebase", "origin", "main")
    git("push", "-q", "origin", "HEAD:main")
    log("已推送到 main")


# --------------------------------------------------------------------------
# The LaunchAgent
# --------------------------------------------------------------------------

def install():
    if not os.path.isdir(os.path.join(CLONE, ".git")):
        subprocess.run(["git", "clone", "-q", REPO_URL, CLONE], check=True)
    if not os.path.exists(os.path.join(CLONE, ".venv", "bin", "python")):
        subprocess.run([sys.executable, "-m", "venv", os.path.join(CLONE, ".venv")], check=True)
    subprocess.run([os.path.join(CLONE, ".venv", "bin", "pip"), "install", "-q", "-r",
                    os.path.join(CLONE, "requirements.txt")], check=True)
    dirs = [os.path.dirname(shutil.which(x) or "") for x in ("git", "codex")] + ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    # Every run starts from origin/main, so a run that died half-way leaves nothing behind, and an
    # updated maintain.py or requirements.txt takes effect the next day.
    shell = ('cd "$CLONE" && git fetch -q origin && git reset -q --hard origin/main && git clean -fdq'
             ' && .venv/bin/pip install -q -r requirements.txt && exec .venv/bin/python scripts/maintain.py')
    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(PLIST, "wb") as fh:
        plistlib.dump({
            "Label": JOB,
            "ProgramArguments": ["/bin/sh", "-c", shell],
            "EnvironmentVariables": {"PATH": ":".join(dict.fromkeys(d for d in dirs if d)), "CLONE": CLONE},
            "StartCalendarInterval": {"Hour": 9, "Minute": 30},
            "StandardOutPath": LOG,
            "StandardErrorPath": LOG,
            "ProcessType": "Background",
        }, fh)
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", domain, PLIST], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", domain, PLIST], check=True)
    print(f"installed {JOB}: daily at 09:30, clone {CLONE}, log {LOG}")
    print(f"run it now: launchctl kickstart {domain}/{JOB}")


def uninstall():
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", PLIST], capture_output=True)
    if os.path.exists(PLIST):
        os.remove(PLIST)
    print(f"removed {JOB}; the clone stays at {CLONE}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=8, help="most flags handed to GPT in one run")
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
