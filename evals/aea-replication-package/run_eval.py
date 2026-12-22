#!/usr/bin/env python3
"""Run the aea-replication-package skill evaluation with any agent CLI.

For each Data Editor repository (aearep-NNNN, holding config.yml with
`openicpsr: <project>` and a report such as REPLICATION.md), an agent reviews the
deposited package blind with the skill, then compares its review with the
report. The agent writes SKILL-REVIEW.md, SKILL-COMPARISON.md and
SKILL-SUMMARY.json into the repository (untracked); aggregate.py adds them up.

Standard library only (Python 3.8+). See README.md for the agent commands.

Examples:
  python3 -I run_eval.py --repos ~/Workspace/Bitbucket/TODAY --agent codex
  python3 -I run_eval.py --repos ... --packages ... --agent opencode --model ollama/qwen3-coder --jobs 2
  python3 -I run_eval.py --repos ... --packages ... --agent claude --only aearep-10021 aearep-9126
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = (HERE / ".." / "..").resolve()
SKILL = ROOT / "skills" / "aea-replication-package"
PACKAGES = ROOT / "aea-skill-review" / "zips"   # ignored by git; inside the repository so sandboxed agents can read it
OUTPUTS = ("SKILL-REVIEW-{TAG}.md", "SKILL-COMPARISON-{TAG}.md", "SKILL-SUMMARY-{TAG}.json")


def slug(text):
    return re.sub(r"[^A-Za-z0-9.]+", "-", text).strip("-").lower()


def outputs(tag):
    return [o.replace("{TAG}", tag) for o in OUTPUTS]

# Each agent: argument list, and whether the prompt goes on stdin ({PROMPT} is replaced
# otherwise). {REPODIR}, {PACKAGE}, {SKILL}, {MODEL} are filled in. Check `--help` of
# your installed version: flags change between releases.
AGENTS = {
    "claude": (["claude", "-p", "--add-dir", "{PACKAGE}", "--add-dir", "{SKILL}",
                "--allowedTools", "Read,Grep,Glob,Write,Bash(python3 -I:*),Bash(pdftotext:*),Bash(ls:*),Bash(find:*),Bash(wc:*),Bash(head:*),Bash(sed:*),Bash(grep:*)",
                "{MODEL_FLAG}"], True),
    "codex": (["codex", "exec", "-s", "workspace-write", "--skip-git-repo-check",
               "-C", "{REPODIR}", "{MODEL_FLAG}", "-"], True),
    "codex-oss": (["codex", "exec", "--oss", "-s", "workspace-write", "--skip-git-repo-check",
                   "-C", "{REPODIR}", "{MODEL_FLAG}", "-"], True),
    "opencode": (["opencode", "run", "{MODEL_FLAG}", "{PROMPT}"], False),
    "omp": (["omp", "-p", "--cwd", "{REPODIR}", "--add-dir", "{PACKAGE}", "--add-dir", "{SKILL}",
             "--skill", "{SKILL}", "--no-session", "--auto-approve", "{MODEL_FLAG}", "{PROMPT}"], False),
}
MODEL_FLAGS = {"claude": "--model", "codex": "-m", "codex-oss": "-m", "opencode": "--model", "omp": "--model"}


def project_id(repo: Path):
    cfg = repo / "config.yml"
    if cfg.exists():
        m = re.search(r"^openicpsr:\s*(\d+)", cfg.read_text(errors="ignore"), re.M)
        if m:
            return m.group(1)
    return None


def download(repo: Path, pid: str, dest: Path, log):
    """Download the deposit with the repository's own downloader (needs ICPSR_EMAIL/ICPSR_PASS)."""
    tool = repo / "tools" / "download_openicpsr-private.py"
    if not tool.exists():
        raise RuntimeError(f"{tool} not found")
    dest.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a") as fh:
        subprocess.run([sys.executable, "-I", str(tool), pid, "."], cwd=dest, stdout=fh,
                       stderr=subprocess.STDOUT, check=True)
    for z in dest.glob("*.zip"):
        if (dest / pid).is_dir():
            z.unlink()


def build_command(agent, model, prompt, repodir, package, custom):
    if custom:
        args, stdin = shlex.split(custom), "{PROMPT}" not in custom
    else:
        args, stdin = AGENTS[agent]
        args = list(args)
    flag = [MODEL_FLAGS.get(agent, "--model"), model] if model else []
    out = []
    for a in args:
        if a == "{MODEL_FLAG}":
            out += flag
            continue
        out.append(a.replace("{REPODIR}", str(repodir)).replace("{PACKAGE}", str(package))
                    .replace("{SKILL}", str(SKILL)).replace("{PROMPT}", prompt))
    return out, (prompt if stdin else None)


def harness_version(a):
    exe = shlex.split(a.command)[0] if a.command else AGENTS[a.agent][0][0]
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
        return (r.stdout or r.stderr).strip().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return None


def record_agent(summary: Path, a, cmd):
    """Add the tag, harness (with version), model, date and command to the agent's summary.
    Token counts are not reported uniformly by agent CLIs; add them when known."""
    try:
        s = json.loads(summary.read_text())
    except (OSError, json.JSONDecodeError):
        return
    s["agent"] = {"tag": a.tag, "harness": a.command or a.agent, "harness_version": a.version,
                  "model": a.model or "default of the harness", "date": datetime.date.today().isoformat(),
                  "command": " ".join(c if len(c) < 120 else "<prompt>" for c in cmd),
                  "tokens": (s.get("agent") or {}).get("tokens")}
    summary.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def unload_models(server, log=print):
    """Unload every model loaded on a llama.cpp router (llama-server in router mode):
    GET {server}/models, then POST {server}/models/unload for each one with status "loaded"."""
    import urllib.request
    base = re.sub(r"/v1/?$", "", server.rstrip("/"))
    try:
        with urllib.request.urlopen(base + "/models", timeout=30) as r:
            models = json.load(r).get("data", [])
    except (OSError, ValueError, AttributeError) as e:   # unreachable, not a llama.cpp router, or no network (sandbox)
        log(f"unload: cannot list models on {base}: {e}")
        return
    for m in models:
        if (m.get("status") or {}).get("value") in ("loaded", "loading"):
            req = urllib.request.Request(base + "/models/unload", data=json.dumps({"model": m["id"]}).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            try:
                urllib.request.urlopen(req, timeout=120).read()
                log(f"unloaded {m['id']} on {base}")
            except (OSError, ValueError) as e:
                log(f"unload of {m['id']} failed: {e}")


def run_one(repo: Path, a):
    name = repo.name
    logdir = Path(a.packages).expanduser() / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    log = logdir / f"{name}-{a.tag}.log"
    if not a.force and all((repo / f).exists() for f in outputs(a.tag)):
        return name, "done earlier"
    pid = project_id(repo)
    if not pid:
        return name, "no openicpsr id in config.yml"
    report = repo / a.report
    if not report.exists():
        return name, f"no {a.report}"
    package = Path(a.packages).expanduser() / name / pid
    if not package.is_dir():
        return name, f"package missing: {package} (use --download)"
    prompt = (HERE / "prompts" / "review.md").read_text()
    for k, v in {"{REPO}": name, "{ID}": pid, "{SKILL}": str(SKILL), "{PACKAGE}": str(package),
                 "{REPODIR}": str(repo), "{REPORT}": a.report, "{TAG}": a.tag}.items():
        prompt = prompt.replace(k, v)
    cmd, stdin = build_command(a.agent, a.model, prompt, repo, package, a.command)
    if a.dry_run:
        shown = [c if len(c) < 120 else c[:60] + "...<prompt>" for c in cmd]
        return name, "would run: " + " ".join(shlex.quote(c) for c in shown) + (" < prompt" if stdin else "")
    with open(log, "a") as fh:
        try:
            r = subprocess.run(cmd, cwd=repo, input=stdin, text=True, stdout=fh,
                               stderr=subprocess.STDOUT, timeout=a.timeout * 60)
        except subprocess.TimeoutExpired:
            return name, "timeout"
    record_agent(repo / f"SKILL-SUMMARY-{a.tag}.json", a, cmd)
    missing = [f for f in outputs(a.tag) if not (repo / f).exists()]
    return name, f"exit {r.returncode}" + (f", missing {', '.join(missing)}" if missing else ", ok")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repos", required=True, help="folder holding aearep-* repositories")
    p.add_argument("--packages", default=str(PACKAGES), help=f"folder for downloaded deposits (<repo>/<project id>/) and logs (default: {PACKAGES})")
    p.add_argument("--agent", choices=sorted(AGENTS), default="codex")
    p.add_argument("--model", help="model name passed to the agent")
    p.add_argument("--tag", help="suffix of this run's files, e.g. codex-astra (default: agent-model)")
    p.add_argument("--command", help="custom agent command; {PROMPT} on the command line, or the prompt goes on stdin")
    p.add_argument("--only", nargs="*", help="repository names to run")
    p.add_argument("--report", default="REPLICATION.md", help="report file to compare with")
    p.add_argument("--jobs", type=int, default=4, help="agents run at the same time")
    p.add_argument("--timeout", type=int, default=60, help="minutes per package")
    p.add_argument("--download", action="store_true", help="download missing deposits from openICPSR")
    p.add_argument("--min-free-gb", type=int, default=40, help="do not download below this much free disk")
    p.add_argument("--force", action="store_true", help="re-run packages that already have all outputs")
    p.add_argument("--dry-run", action="store_true", help="show what would run")
    p.add_argument("--unload-server", metavar="URL",
                   help="llama.cpp router (e.g. http://cv-ai:11434): unload all its models before and after this run")
    a = p.parse_args()
    a.tag = slug(a.tag or "-".join(x for x in (a.agent if not a.command else "custom", a.model) if x))
    a.version = None if a.dry_run else harness_version(a)

    repos = sorted(d for d in Path(a.repos).expanduser().glob("aearep-*") if d.is_dir())
    if a.only:
        repos = [d for d in repos if d.name in set(a.only)]
    if not repos:
        sys.exit("no aearep-* repositories found")
    # Downloads one at a time (disk space and server load), then agents in parallel.
    if a.download and not a.dry_run:
        for d in repos:
            pid = project_id(d)
            pkgroot = Path(a.packages).expanduser() / d.name
            if not pid or (pkgroot / pid).is_dir():
                continue
            pkgroot.parent.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(pkgroot.parent).free < a.min_free_gb * 2**30:
                print(f"{d.name:24} not downloaded: less than {a.min_free_gb} GB free", flush=True)
                break
            try:
                download(d, pid, pkgroot, pkgroot.parent / "logs" / f"{d.name}.log")
                print(f"{d.name:24} downloaded", flush=True)
            except (subprocess.CalledProcessError, RuntimeError) as e:
                print(f"{d.name:24} download failed: {e}", flush=True)
    if a.unload_server and not a.dry_run:
        unload_models(a.unload_server)
    try:
        with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
            for name, status in ex.map(lambda d: run_one(d, a), repos):
                print(f"{name:24} {status}", flush=True)
    finally:
        if a.unload_server and not a.dry_run:
            unload_models(a.unload_server)


if __name__ == "__main__":
    main()
