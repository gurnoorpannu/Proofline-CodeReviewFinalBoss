"""Checks the harness without GitHub: python3 -m unittest discover tests"""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bench  # noqa: E402

T0 = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


class FakeGitHub:
    """Stands in for git and gh: PRs it creates, bot comments a test adds."""

    def __init__(self):
        self.prs, self.comments, self.calls, self.checks = {}, {}, [], []

    def run(self, *cmd, input=None, env=None):
        self.calls.append(cmd)
        if cmd[:3] == ("gh", "pr", "create"):
            head = cmd[cmd.index("--head") + 1]
            number = len(self.prs) + 1
            self.prs[head] = number
            return f"https://github.com/me/run/pull/{number}\n"
        return ""

    def gh_json(self, *args):
        if args[:2] == ("pr", "list"):
            head = args[args.index("--head") + 1]
            n = self.prs.get(head)
            return [{"number": n, "url": f"https://github.com/me/run/pull/{n}"}] if n else []
        if args[0] == "api" and args[-1].endswith("/check-runs"):
            return [{"check_runs": self.checks}]
        if args[0] == "api":
            path = args[-1]
            number = int(path.split("/")[-2])
            kind = path.split("/")[-3] + "/" + path.split("/")[-1]  # e.g. issues/comments
            return [[c for c in self.comments.get(number, []) if c["_kind"] == kind]]
        raise AssertionError(args)


class HarnessTest(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "providers.json").write_text(json.dumps({
            "bot": {"repo": "me/run", "bots": ["bot[bot]"], "names": ["BotCo"], "trigger": None},
            "quiet": {"repo": "me/q", "bots": ["quiet[bot]"], "apps": ["quietapp"], "trigger": None}}))
        for case in bench.HEADS:
            d = tmp / "cases" / case
            d.mkdir(parents=True)
            (d / "title.txt").write_text(f"Case {case}")
            (d / "body.md").write_text("Body")
            (d / "evidence.md").write_text("Snapshot")
        self.fake = FakeGitHub()
        self.clock = T0
        patches = [
            mock.patch.multiple(bench, ROOT=tmp, ATTEMPTS=tmp / "results/attempts",
                                EVIDENCE=tmp / "results/evidence", GRADING=tmp / "grading",
                                run=self.fake.run, gh_json=self.fake.gh_json,
                                upstream=lambda: "cache", now=lambda: self.clock),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.tmp = tmp

    def comment(self, pr, body, at, login="bot[bot]", kind="issues/comments", user_type="Bot"):
        self.fake.comments.setdefault(pr, []).append({
            "_kind": kind, "user": {"login": login, "type": user_type}, "body": body,
            "created_at": bench.stamp(at), "updated_at": bench.stamp(at)})

    def test_open_is_idempotent_and_resumes_after_a_crash(self):
        bench.cmd_open("bot", ["01", "02"], "code", "r1")
        bench.cmd_open("bot", ["01", "02"], "code", "r1")
        self.assertEqual(len(self.fake.prs), 2)
        # Crash after the PR was created but before the attempt was saved: the PR is reused.
        (bench.ATTEMPTS / "bot--02--code--r1.json").unlink()
        bench.cmd_open("bot", ["02"], "code", "r1")
        self.assertEqual(len(self.fake.prs), 2)
        self.assertEqual(bench.load("bot--02--code--r1")["pr"], 2)

    def test_snapshot_only_opens_cases_with_a_snapshot(self):
        bench.cmd_open("bot", sorted(bench.HEADS), "snapshot", "r1")
        self.assertEqual(sorted(a["case"] for a in bench.all_attempts()), ["04", "05", "06"])

    def test_collect_waits_for_the_bot_to_settle_and_ignores_others(self):
        bench.cmd_open("bot", ["01", "02"], "code", "r1")
        self.comment(1, "Review in progress", T0 + timedelta(minutes=2))
        self.comment(1, "LGTM from a human", T0 + timedelta(minutes=1), login="me", user_type="User")
        self.clock = T0 + timedelta(minutes=5)
        bench.cmd_collect()
        self.assertEqual(bench.load("bot--01--code--r1")["status"], "open")
        self.clock = T0 + timedelta(minutes=30)
        bench.cmd_collect()
        a = bench.load("bot--01--code--r1")
        self.assertEqual(a["status"], "reviewed")
        saved = json.loads((self.tmp / a["evidence"]).read_text())
        self.assertEqual([i["body"] for i in saved], ["Review in progress"])
        self.assertEqual(bench.load("bot--02--code--r1")["status"], "open")
        self.clock = T0 + timedelta(minutes=61)
        bench.cmd_collect()
        self.assertEqual(bench.load("bot--02--code--r1")["status"], "no-response")

    def test_a_quiet_review_reported_only_as_a_check_run_counts_as_reviewed(self):
        bench.cmd_open("quiet", ["07"], "code", "r1")
        check = {"app": {"slug": "quietapp"}, "name": "Q", "status": "in_progress", "conclusion": None,
                 "started_at": bench.stamp(T0), "completed_at": None, "output": {"title": "running"}}
        self.fake.checks.append(check)
        self.clock = T0 + timedelta(minutes=30)
        bench.cmd_collect()
        self.assertEqual(bench.load("quiet--07--code--r1")["status"], "open")  # still running
        check.update(status="completed", conclusion="success", completed_at=bench.stamp(T0 + timedelta(minutes=3)),
                     output={"title": "No new findings"})
        self.fake.checks.append({**check, "app": {"slug": "someone-else"}})
        bench.cmd_collect()
        a = bench.load("quiet--07--code--r1")
        self.assertEqual(a["status"], "reviewed")
        saved = json.loads((self.tmp / a["evidence"]).read_text())
        self.assertEqual([(i["kind"], i["user"]["login"]) for i in saved], [("check", "quietapp")])

    def test_blind_hides_the_provider_and_the_table_counts_honestly(self):
        bench.cmd_open("bot", ["01", "02", "03"], "code", "r1")
        bench.cmd_open("bot", ["01"], "code", "r2")
        self.comment(1, "BotCo found an off-by-one", T0)
        self.clock = T0 + timedelta(minutes=30)
        bench.cmd_collect()
        bench.cmd_mark("bot--03--code--r1", "quota", "free limit reached")
        bench.cmd_blind()
        key = json.loads((bench.GRADING / "blind-key.json").read_text())
        (code,) = [c for c, aid in key.items() if aid == "bot--01--code--r1"]
        text = (bench.GRADING / "blind" / f"{code}.md").read_text()
        self.assertNotIn("BotCo", text)
        self.assertIn("REVIEWER found an off-by-one", text)
        stub = json.loads((bench.GRADING / "grades.jsonl").read_text())
        self.assertEqual((stub["code"], stub["case"], stub["defect"]), (code, "01", None))
        self.assertIn("| bot | ungraded |", bench.table())
        bench.cmd_blind()  # re-running keeps one line per review
        self.assertEqual(len((bench.GRADING / "grades.jsonl").read_text().splitlines()), 1)
        (bench.GRADING / "grades.jsonl").write_text(json.dumps(
            {**stub, "defect": "caught", "false_alarms": 1, "claims": [{"label": "valid-extra", "claim": "x"}]}) + "\n")
        out = bench.table()
        self.assertIn("| bot | caught +1FA +1extra | open | quota | — | — | — | — | — | 1/1 | 1 in 1 |", out)
        self.assertIn("attempts: 3 · completed reviews: 1 · repeats: 1", out)
        self.assertIn("| bot | 1/1 | 100%–100% | 2 | 1 | 67% |", bench.stats(samples=50))
        (bench.GRADING / "grades.jsonl").write_text(json.dumps(
            {**stub, "defect": "caught", "false_alarms": 0, "ambiguous": True}) + "\n")
        self.assertIn("| bot | 0/1 | 0%–0% |", bench.stats(samples=50, strict=True))


if __name__ == "__main__":
    unittest.main()
