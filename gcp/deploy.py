"""Deploy the starter's report workload to GCP and verify one invocation.

The AWS account for this run was suspended at signup, so the trace runs on GCP. Two things are
reused unchanged: the starter's Lambda handler (aws/handler.py) and its verify check
(aws/deploy.py: verify_response). Only the cloud wrapper is new: a private Cloud Run function,
deployed from GitHub Actions through keyless Workload Identity Federation.

    python3 gcp/deploy.py stage  --output DIR       app + handler from the checked-out commit
    python3 gcp/deploy.py smoke  --source DIR       call the staged function locally
    python3 gcp/deploy.py deploy --source DIR --project P --region R --runtime-sa EMAIL
    python3 gcp/deploy.py verify --project P --region R
    python3 gcp/deploy.py delete --project P --region R
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "aws"))
import deploy as aws  # noqa: E402  (the starter's packager: REQUEST, revision, verify_response)

NAME = "ai-review-bench"

ENTRY = '''"""Cloud Run function wrapper around the starter's unchanged Lambda handler."""

import os
from types import SimpleNamespace

import functions_framework

import handler

handler.SOURCE_COMMIT = os.environ["SOURCE_COMMIT"]


@functions_framework.http
def report(request):
    trace = request.headers.get("X-Cloud-Trace-Context", "").split("/")[0]
    request_id = trace or request.headers.get("Function-Execution-Id", "")
    return handler.handler(request.get_json(), SimpleNamespace(aws_request_id=request_id))
'''


def stage(output, commit):
    """Write the commit's app, migrations and handler, plus the wrapper, into one source dir."""
    out = Path(output)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    paths = ["reports.py", "aws/handler.py",
             *aws.git("ls-tree", "-r", "--name-only", commit, "migrations/").splitlines()]
    for path in paths:
        dest = out / ("handler.py" if path == "aws/handler.py" else path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(aws.git("show", f"{commit}:{path}"))
    (out / "main.py").write_text(ENTRY)
    (out / "requirements.txt").write_text("functions-framework==3.*\n")
    (out / "SOURCE_COMMIT").write_text(commit + "\n")
    print(f"staged {commit[:12]} in {out}")


def smoke(source):
    """Run the staged handler in a fresh interpreter, as a cold start would, without the framework."""
    source = Path(source).resolve()
    commit = (source / "SOURCE_COMMIT").read_text().strip()
    driver = f"""
import json, sys, tempfile
from types import SimpleNamespace
sys.path.insert(0, {str(source)!r})
import handler
handler.SOURCE_COMMIT = {commit!r}
print(json.dumps(handler.handler({json.dumps(aws.REQUEST)}, SimpleNamespace(aws_request_id="local-smoke"))))
"""
    with tempfile.TemporaryDirectory() as tmp:
        out = subprocess.run([sys.executable, "-I", "-c", driver], cwd=tmp, capture_output=True, text=True, check=True)
    aws.verify_response(json.loads(out.stdout), commit)


def gcloud(*args):
    return subprocess.run(["gcloud", *args], capture_output=True, text=True, check=True).stdout


def deploy(source, project, region, runtime_sa):
    commit = (Path(source) / "SOURCE_COMMIT").read_text().strip()
    gcloud("functions", "deploy", NAME, "--gen2", "--project", project, "--region", region,
           "--runtime", "python312", "--source", str(source), "--entry-point", "report",
           "--trigger-http", "--no-allow-unauthenticated", "--service-account", runtime_sa,
           "--memory", "256Mi", "--timeout", "10s", "--max-instances", "1",
           "--set-env-vars", f"SOURCE_COMMIT={commit}", "--quiet")
    print(f"deployed {commit[:12]} as {NAME} in {project}/{region}")


def verify(project, region):
    """Invoke the private function with the caller's identity and apply the starter's checks."""
    out = gcloud("functions", "call", NAME, "--gen2", "--project", project, "--region", region,
                 "--data", json.dumps(aws.REQUEST))
    aws.verify_response(json.loads(out), aws.revision())


def delete(project, region):
    gcloud("functions", "delete", NAME, "--gen2", "--project", project, "--region", region, "--quiet")
    print(f"deleted {NAME}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--output", required=True)
    sub.add_parser("smoke").add_argument("--source", required=True)
    for name in ("deploy", "verify", "delete"):
        c = sub.add_parser(name)
        c.add_argument("--project", required=True)
        c.add_argument("--region", required=True)
        if name == "deploy":
            c.add_argument("--source", required=True)
            c.add_argument("--runtime-sa", required=True)
    a = p.parse_args()
    if a.command == "stage":
        stage(a.output, aws.revision())
    elif a.command == "smoke":
        smoke(a.source)
    elif a.command == "deploy":
        deploy(a.source, a.project, a.region, a.runtime_sa)
    elif a.command == "verify":
        verify(a.project, a.region)
    else:
        delete(a.project, a.region)


if __name__ == "__main__":
    main()
