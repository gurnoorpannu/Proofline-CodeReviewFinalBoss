"""Run AI pull request reviewers on the review cases and record every attempt.

    python3 bench.py setup   PROVIDER                 create its private run repository
    python3 bench.py isolation [PROVIDER ..]          check each run repo hears only its own bot
    python3 bench.py open    PROVIDER [--cases ..] [--condition code|snapshot] [--run r1]
    python3 bench.py collect [PROVIDER]               save first responses that have settled
    python3 bench.py mark    ATTEMPT STATUS --note ..  quota / error / not-installed
    python3 bench.py status                           list attempts
    python3 bench.py blind                            write provider-hidden reviews for grading
    python3 bench.py table                            print the coverage table
    python3 bench.py stats [--strict]                 recall, precision and bootstrap intervals

Every command can be re-run. Finished attempts are skipped, so an interrupted run resumes
where it stopped. Needs Python 3.10+, git, and the GitHub CLI signed in. See PROTOCOL.md.
"""

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
ATTEMPTS = RESULTS / "attempts"
EVIDENCE = RESULTS / "evidence"
GRADING = ROOT / "grading"
CACHE = ROOT / ".cache" / "upstream.git"
UPSTREAM = "https://github.com/prooflinedev/ai-review-benchmarks.git"

BASE = "9b5ac64ab0d3ba414c5edec1e64fcdf8b3b19a1a"  # upstream pilot/base
HEADS = {  # upstream pilot/NN, pinned so a moved branch can't change the batch
    "01": "b42257746fa78caad922340082a2a27ed00cdeb8",
    "02": "9d551b83dc3a9b0c30868859ea97feef934e7b9b",
    "03": "6cca1e909a083c5a7f3fefc60ba637c2c84c411c",
    "04": "420baea889887b127f1c87d99f728e40f7664996",
    "05": "1f6f2a4d891c1481ae09c816fac4edcf361c45f1",
    "06": "fcb0c2a94196532d3d49af8d99d731474b00c1c2",
    "07": "68ef658388c5cc9ec890d030918fb6a0b36ea369",
    "08": "f869d7c350ead2a39bbb37b1e5b24aa4cbaa790a",
}
HELD_OUT = {  # written after the freeze (PROTOCOL.md, familiarity probe); built from cases/H1/change.patch
    "H1": "bdbe9fad9cff97ffffc3d256aa80008da9795f1d",
}
SNAPSHOT_CASES = {"04", "05", "06"}
WINDOW = timedelta(minutes=60)
SETTLE = timedelta(minutes=10)
IGNORED_BOTS = {"github-actions[bot]", "dependabot[bot]"}
FINAL = {"reviewed", "no-response", "quota", "error", "not-installed"}


# --- plumbing (tests replace these two) ---------------------------------------------------

def run(*cmd, input=None, env=None):
    env = {**os.environ, **env} if env else None
    return subprocess.run(cmd, input=input, capture_output=True, text=True, check=True, env=env).stdout


def gh_json(*args):
    out = run("gh", *args)
    return json.loads(out) if out.strip() else None


def now():
    return datetime.now(timezone.utc)


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


# --- ledger: one JSON file per attempt, written atomically ----------------------------------

def attempt_id(provider, case, condition, run_id):
    return f"{provider}--{case}--{condition}--{run_id}"


def load(aid):
    path = ATTEMPTS / f"{aid}.json"
    return json.loads(path.read_text()) if path.exists() else None


def save(attempt):
    ATTEMPTS.mkdir(parents=True, exist_ok=True)
    path = ATTEMPTS / f"{attempt['id']}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(attempt, indent=2) + "\n")
    tmp.replace(path)


def all_attempts():
    return [json.loads(p.read_text()) for p in sorted(ATTEMPTS.glob("*.json"))]


def providers():
    return json.loads((ROOT / "providers.json").read_text())


# --- commands -----------------------------------------------------------------------------

def upstream():
    """A local bare mirror of the upstream pilot branches."""
    if not CACHE.exists():
        run("git", "init", "-q", "--bare", str(CACHE))
    run("git", "-C", str(CACHE), "fetch", "-q", UPSTREAM, "+refs/heads/pilot/*:refs/heads/pilot/*")
    return str(CACHE)


def push(repo, sha, branch):
    run("git", "-C", upstream(), "push", "-q", "--force",
        f"https://github.com/{repo}.git", f"{sha}:refs/heads/{branch}")


def baseline_commit():
    """pilot/base plus the baseline reviewer workflow, as one commit with a fixed date (same sha every time)."""
    git = lambda *a, input=None: run("git", "-C", upstream(), *a, input=input).strip()
    blob = lambda path: git("hash-object", "-w", "--stdin", input=(ROOT / path).read_text())
    workflows = git("mktree", input=f"100644 blob {blob('baseline/review.yml')}\treview.yml\n")
    github = git("mktree", input=f"040000 tree {workflows}\tworkflows\n100644 blob {blob('baseline/review.py')}\treview.py\n")
    tree = git("mktree", input=git("ls-tree", BASE) + f"\n040000 tree {github}\t.github\n")
    fixed = "2026-12-06T00:00:00Z"
    return run("git", "-C", upstream(), "commit-tree", tree, "-p", BASE, "-m", "Add pull request review workflow",
               env={"GIT_AUTHOR_DATE": fixed, "GIT_COMMITTER_DATE": fixed}).strip()


def head(case):
    """The pinned head commit for a case. Held-out cases are rebuilt from their patch and checked."""
    if case in HEADS:
        return HEADS[case]
    fixed = {"GIT_AUTHOR_NAME": "Report service", "GIT_AUTHOR_EMAIL": "reports@example.invalid",
             "GIT_COMMITTER_NAME": "Report service", "GIT_COMMITTER_EMAIL": "reports@example.invalid",
             "GIT_AUTHOR_DATE": "2026-12-06T00:00:00Z", "GIT_COMMITTER_DATE": "2026-12-06T00:00:00Z",
             "GIT_INDEX_FILE": str(CACHE.parent / f"index-{case}")}
    repo = upstream()
    run("git", "-C", repo, "read-tree", BASE, env=fixed)
    run("git", "-C", repo, "apply", "--cached", "-p0", str(ROOT / "cases" / case / "change.patch"), env=fixed)
    tree = run("git", "-C", repo, "write-tree", env=fixed).strip()
    title = (ROOT / "cases" / case / "title.txt").read_text().strip()
    sha = run("git", "-C", repo, "commit-tree", tree, "-p", BASE, "-m", title, env=fixed).strip()
    if sha != HELD_OUT[case]:
        sys.exit(f"{case} rebuilt as {sha}, pinned {HELD_OUT[case]}: the patch changed")
    return sha


def cmd_setup(provider):
    cfg = providers()[provider]
    repo = cfg["repo"]
    try:
        run("gh", "repo", "view", repo, "--json", "name")
    except subprocess.CalledProcessError:
        run("gh", "repo", "create", repo, "--private",
            "--description", "Report scheduling service")
    if cfg.get("model"):  # a GitHub Models baseline: main also carries the review workflow
        push(repo, baseline_commit(), "main")
        run("gh", "variable", "set", "REVIEW_MODEL", "--repo", repo, "--body", cfg["model"])
        print(f"{repo}: main = pilot/base + review workflow, model {cfg['model']}. Ready: python3 bench.py open {provider}")
        return
    push(repo, BASE, "main")
    print(f"{repo}: main = pilot/base {BASE[:12]}")
    print(f"Next: install the {provider} reviewer on {repo} only, then: python3 bench.py open {provider}")


def cmd_isolation(names):
    """Open one harmless non-case PR per run repo and report which bots answered it.

    Run this after installing reviewers and before `open`: a bot from another provider on a run
    repository means an install is wider than one repository. The check PR never touches a case.
    """
    cfg = providers()
    names = names or [n for n, c in cfg.items() if not c.get("model")]
    known = {login: n for n, c in cfg.items() for login in [*c.get("bots", []), *c.get("apps", [])]}
    fixed = {"GIT_AUTHOR_DATE": "2026-12-06T00:00:00Z", "GIT_COMMITTER_DATE": "2026-12-06T00:00:00Z"}
    git = lambda *a, input=None: run("git", "-C", upstream(), *a, input=input, env=fixed).strip()
    # A one-word code change: some reviewers skip documentation-only PRs, which would look like a missing install.
    console = git("show", f"{BASE}:console.py").replace(
        'description="Schedule reports and inspect deliveries."', 'description="Schedule reports and inspect their deliveries."')
    blob = git("hash-object", "-w", "--stdin", input=console + "\n")
    listing = git("ls-tree", BASE).splitlines()
    tree = git("mktree", input="\n".join(
        f"100644 blob {blob}\tconsole.py" if l.endswith("\tconsole.py") else l for l in listing) + "\n")
    sha = git("commit-tree", tree, "-p", BASE, "-m", "Reword the console description")
    for name in names:
        repo = cfg[name]["repo"]
        found = gh_json("pr", "list", "-R", repo, "--head", "wording-check", "--state", "open", "--json", "number")
        if not found:
            push(repo, sha, "wording-check")
            run("gh", "pr", "create", "-R", repo, "--base", "main", "--head", "wording-check",
                "--title", "Reword the console description", "--body", "Wording only.")
            print(f"{name}: check PR opened on {repo}; run this again in a few minutes")
            continue
        apps = [a for c in cfg.values() for a in c.get("apps", [])]
        logins = {i["user"]["login"] for i in bot_items(repo, found[0]["number"], [], apps, sha)}
        foreign = sorted(l for l in logins if known.get(l, name) != name)
        mine = {*cfg[name].get("bots", []), *cfg[name].get("apps", [])}
        own = mine & logins if mine else logins - set(known)
        verdict = "FOREIGN BOTS: " + ", ".join(foreign) if foreign else ("ok" if own else "own bot not seen yet")
        print(f"{name:<12} {repo:<40} bots seen: {sorted(logins) or '-'}  -> {verdict}")


def pr_body(case, condition):
    body = (ROOT / "cases" / case / "body.md").read_text().strip()
    if condition == "snapshot":
        body += "\n\n## Deployment snapshot\n\n" + (ROOT / "cases" / case / "evidence.md").read_text().strip()
    return body + "\n"


def cmd_open(provider, cases, condition, run_id):
    cfg = providers()[provider]
    repo = cfg["repo"]
    for case in cases:
        if condition == "snapshot" and case not in SNAPSHOT_CASES:
            continue
        aid = attempt_id(provider, case, condition, run_id)
        if load(aid):
            print(f"{aid}: already recorded, skipping")
            continue
        branch = f"{run_id}-{condition}/{case}"
        push(repo, head(case), branch)
        # A PR that exists without an attempt file means an earlier run stopped here: reuse it.
        found = gh_json("pr", "list", "-R", repo, "--head", branch, "--state", "all",
                        "--json", "number,url")
        if found:
            number, url = found[0]["number"], found[0]["url"]
        else:
            title = (ROOT / "cases" / case / "title.txt").read_text().strip()
            url = run("gh", "pr", "create", "-R", repo, "--base", "main", "--head", branch,
                      "--title", title, "--body-file", "-", input=pr_body(case, condition)).strip()
            number = int(url.rstrip("/").rsplit("/", 1)[1])
        if cfg.get("trigger"):
            run("gh", "pr", "comment", str(number), "-R", repo, "--body", cfg["trigger"])
        save({
            "id": aid, "provider": provider, "case": case, "condition": condition, "run": run_id,
            "repeat": run_id != "r1", "repo": repo, "pr": number, "url": url,
            "base": BASE, "head": head(case), "trigger": cfg.get("trigger") or "auto on PR open",
            "plan": cfg.get("plan", ""), "opened_at": stamp(now()), "status": "open",
        })
        print(f"{aid}: opened {url}")


def bot_items(repo, number, bots, apps=(), head_sha=None):
    """Every review, inline comment and PR comment by the provider's bot, plus its check runs.

    Some reviewers (Proofline) report a review with no findings only as a check run, so a quiet
    review must not be mistaken for no response. A check run still in progress counts as the
    bot still writing.
    """
    items = []
    if apps and head_sha:
        for page in gh_json("api", "--paginate", "--slurp", f"repos/{repo}/commits/{head_sha}/check-runs") or []:
            for run_ in page.get("check_runs", []):
                if run_["app"]["slug"] in apps:
                    out = run_.get("output") or {}
                    done = run_["status"] == "completed"
                    items.append({"kind": "check", "user": {"login": run_["app"]["slug"], "type": "Bot"},
                                  "body": f"**{out.get('title') or run_['name']}** ({run_.get('conclusion')})\n\n"
                                          f"{out.get('summary') or ''}\n\n{out.get('text') or ''}".strip(),
                                  "created_at": run_["started_at"],
                                  "updated_at": run_["completed_at"] if done else stamp(now()),
                                  "html_url": run_.get("html_url"), "raw": run_})
    for kind, path in (("review", f"repos/{repo}/pulls/{number}/reviews"),
                       ("inline", f"repos/{repo}/pulls/{number}/comments"),
                       ("comment", f"repos/{repo}/issues/{number}/comments")):
        for page in gh_json("api", "--paginate", "--slurp", path) or []:
            for item in page:
                login = (item.get("user") or {}).get("login", "")
                is_bot = (item.get("user") or {}).get("type") == "Bot"
                if (login in bots) if bots else (is_bot and login not in IGNORED_BOTS):
                    items.append({"kind": kind, **item})
    created = lambda i: i.get("created_at") or i.get("submitted_at") or ""
    return sorted(items, key=created)


def cmd_collect(provider=None):
    cfg = providers()
    for a in all_attempts():
        if a["status"] != "open" or (provider and a["provider"] != provider):
            continue
        c = cfg[a["provider"]]
        items = bot_items(a["repo"], a["pr"], c.get("bots", []), c.get("apps", []), a["head"])
        t = now()
        if items:
            last = max(parse(i.get("updated_at") or i.get("submitted_at")) for i in items)
            if t - last < SETTLE:
                print(f"{a['id']}: bot still writing, check again later")
                continue
            EVIDENCE.mkdir(parents=True, exist_ok=True)
            (EVIDENCE / f"{a['id']}.json").write_text(json.dumps(items, indent=2) + "\n")
            first = items[0].get("created_at") or items[0].get("submitted_at")
            a.update(status="reviewed", first_response_at=first, collected_at=stamp(t),
                     evidence=f"results/evidence/{a['id']}.json")
        elif t - parse(a["opened_at"]) > WINDOW:
            a.update(status="no-response", collected_at=stamp(t))
        else:
            print(f"{a['id']}: waiting")
            continue
        save(a)
        print(f"{a['id']}: {a['status']}")


def cmd_mark(aid, status, note):
    a = load(aid)
    if not a:
        sys.exit(f"no attempt {aid}")
    a.update(status=status, note=note, marked_at=stamp(now()))
    save(a)
    print(f"{aid}: {status}")


def cmd_status():
    for a in all_attempts():
        print(f"{a['status']:<14} {a['id']:<40} {a['url']}")


def cmd_blind():
    """Write each settled review under a random code, with provider names removed."""
    key_path = GRADING / "blind-key.json"
    key = json.loads(key_path.read_text()) if key_path.exists() else {}
    names = [n for c in providers().values() for n in [*c.get("names", []), *c.get("bots", [])]]
    hide = re.compile("|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)), re.I)
    out = GRADING / "blind"
    out.mkdir(parents=True, exist_ok=True)
    for a in all_attempts():
        if a["status"] != "reviewed":
            continue
        code = next((c for c, aid in key.items() if aid == a["id"]), None)
        if not code:
            code = secrets.token_hex(3)
            key[code] = a["id"]
        parts = [f"# Review {code}\n\nCase {a['case']}, condition `{a['condition']}`\n"]
        for item in json.loads((ROOT / a["evidence"]).read_text()):
            where = f" on `{item['path']}` line {item.get('line')}" if item.get("path") else ""
            parts.append(f"\n## {item['kind']}{where}\n\n{hide.sub('REVIEWER', item.get('body') or '')}\n")
        (out / f"{code}.md").write_text("".join(parts))
    key_path.write_text(json.dumps(key, indent=2) + "\n")
    # One blank line per new review in grades.jsonl: the grader fills in the nulls, nothing else.
    path = GRADING / "grades.jsonl"
    lines = path.read_text().splitlines() if path.exists() else []
    have = {json.loads(l)["code"] for l in lines if l.strip()}
    for code in sorted(set(key) - have):
        aid = key[code].split("--")
        lines.append(json.dumps({"code": code, "case": aid[1], "condition": aid[2],
                                 "defect": None, "false_alarms": None, "claims": [], "reason": "",
                                 "grader": "", "ambiguous": False}))
    path.write_text("\n".join(lines) + "\n")
    print(f"{len(key)} reviews in grading/blind/. Fill in the nulls in grading/grades.jsonl "
          "(defect: caught | missed | context | n/a; see PROTOCOL.md) before opening blind-key.json.")


def grades():
    path = GRADING / "grades.jsonl"
    key_path = GRADING / "blind-key.json"
    if not path.exists() or not key_path.exists():
        return {}
    key = json.loads(key_path.read_text())
    lines = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    return {key[g["code"]]: g for g in lines if g["code"] in key and g.get("defect") is not None}


def cell(a, g):
    if a["status"] != "reviewed":
        return a["status"]
    if not g:
        return "ungraded"
    text = {"caught": "caught", "missed": "missed", "context": "context", "n/a": "ok"}[g["defect"]]
    if g["defect"] == "n/a" and g.get("false_alarms"):
        text = "noisy"
    if g.get("false_alarms"):
        text += f" +{g['false_alarms']}FA"
    extras = sum(c.get("label") == "valid-extra" for c in g.get("claims", []))
    if extras:
        text += f" +{extras}extra"
    return text


def table():
    attempts = [a for a in all_attempts() if not a["repeat"]]
    graded = grades()
    lines = []
    for condition in ("code", "snapshot"):
        rows = [a for a in attempts if a["condition"] == condition]
        if not rows:
            continue
        held = sorted({a["case"] for a in rows} & set(HELD_OUT))
        cases = sorted(HEADS) + held if condition == "code" else sorted(SNAPSHOT_CASES)
        names = sorted({a["provider"] for a in rows})
        lines += [f"\n### Condition: {condition}\n",
                  "| Provider | " + " | ".join(cases) + " | Caught | False alarms |",
                  "| --- |" + " --- |" * (len(cases) + 2)]
        for p in names:
            mine = {a["case"]: a for a in rows if a["provider"] == p}
            g = [graded.get(mine[c]["id"]) for c in cases if c in mine]
            g = [x for x in g if x]
            defect_cases = [x for x in g if x["defect"] != "n/a"]
            caught = sum(x["defect"] == "caught" for x in defect_cases)
            fa = sum(x.get("false_alarms", 0) for x in g)
            cells = [cell(mine[c], graded.get(mine[c]["id"])) if c in mine else "—" for c in cases]
            lines.append(f"| {p} | " + " | ".join(cells) + f" | {caught}/{len(defect_cases)} | {fa} in {len(g)} |")
    done = [a for a in attempts if a["status"] == "reviewed"]
    repeats = [a for a in all_attempts() if a["repeat"]]
    lines += ["",
              f"Distinct providers: {len({a['provider'] for a in attempts})} · "
              f"distinct cases: {len({a['case'] for a in attempts})} · "
              f"attempts: {len(attempts)} · completed reviews: {len(done)} · repeats: {len(repeats)}",
              "`—` = not attempted. Caught = key defect found / graded cases that have one."]
    return "\n".join(lines)


def stats(samples=10000, seed=0, strict=False):
    """Recall and precision per provider, with paired-bootstrap 95% intervals over cases.

    Paired: every resample draws the same cases for every provider, so a gap between two
    providers is judged on the cases they both reviewed. Seeded, so the output is reproducible.
    strict=True re-reads every ambiguous call the harsh way: caught -> missed, extras dropped.
    """
    import random
    attempts = [a for a in all_attempts() if not a["repeat"] and a["status"] == "reviewed"]
    graded = grades()
    lines = []
    for condition in ("code", "snapshot"):
        by = {}  # provider -> case -> grade
        for a in attempts:
            g = graded.get(a["id"])
            if a["condition"] == condition and g:
                if strict and g.get("ambiguous"):
                    g = {**g, "defect": "missed" if g["defect"] == "caught" else g["defect"],
                         "claims": [c for c in g.get("claims", []) if c.get("label") != "valid-extra"]}
                by.setdefault(a["provider"], {})[a["case"]] = g
        if not by:
            continue
        names = sorted(by)
        shared = sorted(set.intersection(*(set(v) for v in by.values())))
        bug_cases = [c for c in shared if any(by[p][c]["defect"] != "n/a" for p in names)]
        caught = {p: [by[p][c]["defect"] == "caught" for c in bug_cases] for p in names}
        rng = random.Random(seed)
        draws = [[rng.randrange(len(bug_cases)) for _ in bug_cases] for _ in range(samples)]
        ci = lambda xs: (sorted(xs)[int(0.025 * len(xs))], sorted(xs)[int(0.975 * len(xs)) - 1])
        rate = lambda p, d: sum(caught[p][i] for i in d) / len(d)
        lines += [f"\n### Condition: {condition} ({len(bug_cases)} cases with a defect, {len(shared)} shared cases)\n",
                  "| Provider | Recall | 95% CI | Right findings | False alarms | Precision |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for p in names:
            g = [by[p][c] for c in shared]
            right = sum(caught[p]) + sum(c.get("label") == "valid-extra" for x in g for c in x.get("claims", []))
            fa = sum(x.get("false_alarms") or 0 for x in g)
            lo, hi = ci([rate(p, d) for d in draws])
            prec = f"{right / (right + fa):.0%}" if right + fa else "n/a"
            lines.append(f"| {p} | {sum(caught[p])}/{len(bug_cases)} | {lo:.0%}–{hi:.0%} | {right} | {fa} | {prec} |")
        lines += ["", "| Pair | Recall gap | 95% CI of gap | Verdict |", "| --- | --- | --- | --- |"]
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                gaps = [rate(a, d) - rate(b, d) for d in draws]
                lo, hi = ci(gaps)
                gap = (sum(caught[a]) - sum(caught[b])) / len(bug_cases)
                verdict = "within noise" if lo <= 0 <= hi else (f"{a} ahead" if lo > 0 else f"{b} ahead")
                lines.append(f"| {a} vs {b} | {gap:+.0%} | {lo:+.0%} to {hi:+.0%} | {verdict} |")
    lines += ["", f"Paired bootstrap over cases, {samples} resamples, seed {seed}"
              + (". Strict reading: ambiguous calls counted against the provider." if strict else ".")]
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("setup").add_argument("provider")
    o = sub.add_parser("open")
    o.add_argument("provider")
    o.add_argument("--cases", nargs="+", default=sorted(HEADS), choices=sorted(HEADS) + sorted(HELD_OUT),
                   help="default: the eight catalog cases; run the held-out H1 after them")
    o.add_argument("--condition", default="code", choices=["code", "snapshot"])
    o.add_argument("--run", default="r1", help="r1 is the main batch; r2+ are repeats")
    sub.add_parser("collect").add_argument("provider", nargs="?")
    m = sub.add_parser("mark")
    m.add_argument("attempt")
    m.add_argument("status", choices=["quota", "error", "not-installed"])
    m.add_argument("--note", required=True, help="what happened, with a link if there is one")
    sub.add_parser("isolation").add_argument("providers", nargs="*")
    sub.add_parser("status")
    sub.add_parser("blind")
    sub.add_parser("table")
    sub.add_parser("stats").add_argument("--strict", action="store_true",
                                         help="count every ambiguous call against the provider")
    args = p.parse_args(argv)
    if args.command == "setup":
        cmd_setup(args.provider)
    elif args.command == "open":
        cmd_open(args.provider, args.cases, args.condition, args.run)
    elif args.command == "collect":
        cmd_collect(args.provider)
    elif args.command == "mark":
        cmd_mark(args.attempt, args.status, args.note)
    elif args.command == "isolation":
        cmd_isolation(args.providers)
    elif args.command == "status":
        cmd_status()
    elif args.command == "blind":
        cmd_blind()
    elif args.command == "table":
        print(table())
    elif args.command == "stats":
        print(stats(strict=args.strict))


if __name__ == "__main__":
    main()
