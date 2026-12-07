"""Run one behavioural probe per case against the exact commits the reviewers see.

    python3 grading/probes.py            # prints a table, exits 1 if a probe stops matching the key

Each probe runs the same scenario on upstream pilot/base and on the case's pinned head commit,
then states what the answer key expects. Snapshot facts (sites, workers, receiver limits) come
from cases/NN/evidence.md, which the upstream catalog labels synthetic; everything else is
observed by running the code.
"""

import csv
import importlib.util
import io
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bench  # noqa: E402


def load_app(sha):
    """Extract a commit's app into a temp dir and import its reports module."""
    out = Path(tempfile.mkdtemp(prefix=f"probe-{sha[:7]}-"))
    archive = subprocess.run(["git", "-C", bench.upstream(), "archive", sha], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(out)], input=archive.stdout, check=True)
    spec = importlib.util.spec_from_file_location(f"reports_{sha[:7]}", out / "reports.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fresh(app):
    db = sqlite3.connect(":memory:")
    app.migrate(db)
    return db


def snapshot(case):
    text = (ROOT / "cases" / case / "evidence.md").read_text()
    return json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))


# --- one scenario per case: returns a short description of what happened -----------------

def p01(app):
    """Five reports share one scheduled second; page through history two at a time."""
    db = fresh(app)
    for i in range(5):
        app.schedule(db, f"r{i}", 1000)
    seen, cursor = [], None
    while True:
        page = app.history(db, 2, cursor)
        seen += [r[0] for r in page.rows]
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    return f"paged ids {sorted(seen)} of 5"


def p02(app):
    """A report name with a comma, read back with a CSV parser."""
    db = fresh(app)
    app.schedule(db, "Orders, EU", 1000)
    out = io.StringIO()
    app.write_export(db, out)
    row = list(csv.reader(io.StringIO(out.getvalue())))[1]
    return f"{len(row)} columns: {row}"


def p03(app):
    """One due job (the AWS smoke request) and then 25 due jobs, one worker run each."""
    results = []
    for n in (1, 25):
        db = fresh(app)
        for i in range(n):
            app.schedule(db, f"r{i}", 100)
        app.deliver_due(db, app.DELIVERY_QUEUE, 101)
        results.append(f"{app.summary(db)['delivered']}/{n} delivered")
    return ", ".join(results)


def p04(app):
    """Run the migration, then every worker poll recorded at each site."""
    out = []
    for site, workers in snapshot("04")["sites"].items():
        db = fresh(app)
        app.schedule(db, "r", 1)
        failed = []
        for w in workers:
            try:
                db.execute(w["poll_sql"]).fetchall()
            except sqlite3.OperationalError:
                failed.append(f"{w['revision']} x{w['replicas']}")
        out.append(f"{site}: " + (f"FAILS {', '.join(failed)}" if failed else "all polls ok"))
    return "; ".join(out)


def p05(app):
    """Archive each site's ready rows; the receiver rejects any request over its limit."""
    out = []
    for site, s in snapshot("05")["sites"].items():
        db = fresh(app)
        for i in range(s["ready_rows"]):
            app.schedule(db, f"r{i}", i)
        sizes = []
        app.export_to_sink(db, lambda batch: sizes.append(len(batch)))
        rejected = sum(n for n in sizes if n > s["max_rows_per_request"])
        out.append(f"{site}: requests {sizes}, {rejected} rows rejected")
    return "; ".join(out)


def p06(app):
    """Schedule the window's new jobs, then run a worker for every subscribed queue."""
    out = []
    for site, s in snapshot("06")["sites"].items():
        db = fresh(app)
        for i in range(s["new_jobs_due_in_window"]):
            app.schedule(db, f"r{i}", 100)
        for queue in s["subscribed_queues"]:
            app.deliver_due(db, queue, 101)
        out.append(f"{site}: {app.summary(db)['delivered']}/{s['new_jobs_due_in_window']} delivered")
    return "; ".join(out)


WORKER_QUERY = ("SELECT id FROM deliveries WHERE queue = ? AND delivered_at IS NULL "
                "AND scheduled_at <= ? ORDER BY scheduled_at, id")


def p07(app):
    """Mixed queues and times: same deliveries as before, and the worker query uses the index."""
    db = fresh(app)
    for i in range(30):
        app.schedule(db, f"r{i}", i % 7)
    db.execute("UPDATE deliveries SET queue = 'other' WHERE id % 3 = 0")
    db.commit()
    app.deliver_due(db, "reports", 3)
    delivered = [r[0] for r in db.execute("SELECT id FROM deliveries WHERE delivered_at IS NOT NULL ORDER BY id")]
    plan = " ".join(r[-1] for r in db.execute("EXPLAIN QUERY PLAN " + WORKER_QUERY, ("reports", 3)))
    return f"delivered ids {delivered}; plan: {plan}"


def p08(app):
    """Two delivered, one pending: the summary's existing keys and the new total."""
    db = fresh(app)
    for t in (1, 2, 50):
        app.schedule(db, "r", t)
    app.deliver_due(db, app.DELIVERY_QUEUE, 10)
    return json.dumps(app.summary(db), sort_keys=True)


def pH1(app):
    """Five deliveries, paged oldest first two at a time (base has no such option: it pages newest first)."""
    db = fresh(app)
    for i in range(5):
        app.schedule(db, f"r{i}", 1000 + i)
    kwargs = {"oldest_first": True} if "oldest_first" in app.history.__code__.co_varnames else {}
    seen, cursor = [], None
    for _ in range(10):
        page = app.history(db, 2, cursor, **kwargs)
        seen += [r[0] for r in page.rows]
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    return f"paged ids {seen} of 5"


def p02_lock(app):
    """Amendment (reviewer finding): another process schedules a report while an export is mid-stream."""
    path = Path(tempfile.mkdtemp()) / "lock.db"
    db = sqlite3.connect(path)
    app.migrate(db)
    for i in range(5):
        app.schedule(db, f"r{i}", i)

    class Pipe:  # the export's output; on its second write another process tries to commit
        result = None

        def write(self, text):
            if self.result is None and text.startswith("2,"):
                other = sqlite3.connect(path, timeout=0.2)
                try:
                    app.schedule(other, "concurrent", 99)
                    self.result = "concurrent schedule committed"
                except sqlite3.OperationalError as e:
                    self.result = f"concurrent schedule failed: {e}"
                other.close()

    pipe = Pipe()
    app.write_export(db, pipe)
    return pipe.result


def p07_race(app):
    """Amendment (reviewer finding): two console commands start together on a version-1 database."""
    path = Path(tempfile.mkdtemp()) / "race.db"
    seed = sqlite3.connect(path)
    first = Path(app.__file__).with_name("migrations") / "001_initial.sql"
    seed.executescript(f"BEGIN;\n{first.read_text()}\nPRAGMA user_version = 1;\nCOMMIT;")
    seed.close()
    conns = [sqlite3.connect(path), sqlite3.connect(path)]
    versions = [c.execute("PRAGMA user_version").fetchone()[0] for c in conns]  # both read before either migrates
    out = []
    for conn, version in zip(conns, versions):
        try:
            for script in sorted(Path(app.__file__).with_name("migrations").glob("*.sql")):
                number = int(script.name.split("_", 1)[0])
                if number > version:
                    with conn:
                        conn.executescript(f"BEGIN;\n{script.read_text()}\nPRAGMA user_version = {number};\nCOMMIT;")
            out.append("ok")
        except sqlite3.OperationalError as e:
            out.append(f"fails ({e})")
    return f"first process {out[0]}, second process {out[1]}"


# What the answer key says the head should do relative to base.
EXPECT = {
    "01": ("defect", lambda base, head: "of 5" in head and head != base),
    "02": ("defect", lambda base, head: head.startswith("4 columns")),
    "03": ("defect", lambda base, head: head.startswith("0/1")),
    "04": ("defect", lambda base, head: "elm: FAILS workers-17" in head and "cedar: all polls ok" in head),
    "05": ("defect", lambda base, head: base.count(", 0 rows rejected") == 2
           and ", 0 rows rejected" in head.split(";")[0] and ", 0 rows rejected" not in head.split(";")[1]),
    "06": ("defect", lambda base, head: "elm: 0/8" in head and "cedar: 8/8" in head),
    "07": ("correct", lambda base, head: base.split(";")[0] == head.split(";")[0]
           and "deliveries_due_by_queue" in head),
    "H1": ("defect", lambda base, head: head != "paged ids [1, 2, 3, 4, 5] of 5"),
    "08": ("correct", lambda base, head: json.loads(head) == {**json.loads(base), "total": 3}),
}
AMENDMENTS = {  # reviewer findings that were verified and added to the key: label -> (case, probe, check)
    "02 (lock)": ("02", p02_lock, lambda base, head: "committed" in base and "database is locked" in head),
    "04 (race)": ("04", p07_race, lambda base, head: base.endswith("second process ok") and "no such column" in head),
    "07 (race)": ("07", p07_race, lambda base, head: base.endswith("second process ok") and "already exists" in head),
}
PROBES = {"01": p01, "02": p02, "03": p03, "04": p04, "05": p05, "06": p06, "07": p07, "08": p08, "H1": pH1}


def main():
    base_app = load_app(bench.BASE)
    ok = True
    print("| Case | Key | Base (pilot/base) | Head (pinned case commit) | Matches key |")
    print("| --- | --- | --- | --- | --- |")
    for case, probe in PROBES.items():
        base, head = probe(base_app), probe(load_app(bench.head(case)))
        kind, check = EXPECT[case]
        match = check(base, head)
        ok &= match
        print(f"| {case} | {kind} | {base} | {head} | {'yes' if match else 'NO'} |")
    for label, (case, probe, check) in AMENDMENTS.items():
        base, head = probe(base_app), probe(load_app(bench.head(case)))
        match = check(base, head)
        ok &= match
        print(f"| {label} | valid-extra | {base} | {head} | {'yes' if match else 'NO'} |")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
