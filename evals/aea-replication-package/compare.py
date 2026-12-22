#!/usr/bin/env python3
"""Compare evaluation runs (tags) on the same packages.

Three steps; the first needs no agents.

  # 1. Side-by-side counts of every run found (or only some tags):
  python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY
  python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY --tags claude-opus-5-5,codex-gpt63-astra

  # 2. Matching: one agent per package lines up the report's action items with
  #    each run's review and writes SKILL-MATCH.json (prompt: prompts/match.md).
  python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY --match --agent claude --model claude-opus-5-5 --jobs 4
  #    (--dry-run shows the commands; --force redoes packages that already have SKILL-MATCH.json)

  # 3. Run step 1 again: once SKILL-MATCH.json files exist, the summary adds the
  #    report items no run raised, the skill fixes, the documentation-gap
  #    candidates (ranked by packages and runs) and the disagreements.

Writes summary-compare.md (in --out-dir, default: the --repos folder, so results about
authors' packages stay out of this public repository). Only packages that have a
summary from every compared tag are compared; the others are listed.
"""
import argparse
import collections
import concurrent.futures
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))          # our own run_eval.py (python -I leaves the script folder out)
import run_eval                         # noqa: E402
from aggregate import REASONS, tokens   # noqa: E402

NAME = re.compile(r"^SKILL-SUMMARY-(.+)\.json$")
MATCH = "SKILL-MATCH.json"
CATEGORIES = ["ok", "skill", "docs", "out-of-scope", "disagreement"]


def load_runs(repos: Path, only):
    """{tag: {repo: summary}}, plus unreadable files."""
    runs, bad = collections.defaultdict(dict), []
    for f in sorted(repos.glob("aearep-*/SKILL-SUMMARY-*.json")):
        tag = NAME.match(f.name).group(1)
        if only and tag not in only:
            continue
        try:
            runs[tag][f.parent.name] = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError) as e:
            bad.append(f"{f.parent.name} ({tag}): {e}")
    return runs, bad


def agent_of(rows):
    ags = [(r.get("agent") or {}) for r in rows]
    pick = lambda k: "; ".join(sorted({str(a.get(k)) for a in ags if a.get(k)})) or "?"
    return pick("harness"), pick("harness_version"), pick("model"), pick("date")


def pct(a, b):
    return f"{100 * a // b}%" if b else "-"


def counts_section(runs, tags, common):
    out = ["## Runs", "",
           "| Tag | Harness | Model | Dates | Report items | Raised | Skill only (confirmed) | Report only | "
           + " | ".join(REASONS) + " | Tokens: total (output) |",
           "|---" * (9 + len(REASONS)) + "|"]
    for t in tags:
        rows = [runs[t][r] for r in common]
        h, v, m, d = agent_of(rows)
        c, rs = collections.Counter(), collections.Counter()
        for r in rows:
            so = r.get("skill_only", [])
            tot, outp = tokens(r)
            c.update(items=r.get("draft_action_items", 0), agreed=r.get("agreed", 0), so=len(so),
                     conf=sum(x.get("confidence") == "confirmed" for x in so),
                     do=len(r.get("draft_only", [])), tok=tot or 0, out=outp or 0)
            rs.update(x.get("reason", "other") for x in r.get("draft_only", []))
        tok = f"{c['tok']:,} ({c['out']:,})" if c["tok"] else "-"
        out.append(f"| {t} | {h} ({v}) | {m} | {d} | {c['items']} | {c['agreed']} ({pct(c['agreed'], c['items'])}) | "
                   f"{c['so']} ({c['conf']}) | {c['do']} | " + " | ".join(str(rs[k]) for k in REASONS) + f" | {tok} |")
    out += ["", "Each run counts the report's items itself, so the item totals can differ between runs. "
            "Step 2 (matching) counts them once for all runs.", "",
            "## Per package: report items raised / items counted", "",
            "| Package | " + " | ".join(tags) + " |", "|---" * (len(tags) + 1) + "|"]
    for r in common:
        out.append(f"| {r} | " + " | ".join(
            f"{runs[t][r].get('agreed', 0)}/{runs[t][r].get('draft_action_items', 0)}" for t in tags) + " |")
    return out


def match_section(repos: Path, tags, common):
    matches = {}
    for r in common:
        f = repos / r / MATCH
        if f.exists():
            try:
                matches[r] = json.loads(f.read_text())
            except json.JSONDecodeError:
                pass
    if not matches:
        return ["", "## Matched report items", "", "No SKILL-MATCH.json yet: run step 2 (--match)."]
    out = ["", f"## Matched report items ({len(matches)} packages)", ""]
    stale = [r for r, m in matches.items() if set(tags) - set(m.get("tags", []))]
    if stale:
        out += [f"Matched before some of these runs existed (re-run --match --force): {', '.join(stale)}", ""]
    cat, raised, nobody = collections.Counter(), collections.Counter(), []
    by_cat = collections.defaultdict(list)
    for r, m in matches.items():
        for it in m.get("report_items", []):
            cat[it.get("category", "?")] += 1
            got = it.get("raised", {})
            for t in tags:
                raised[t, got.get(t, "no")] += 1
            if all(got.get(t, "no") == "no" for t in tags):
                nobody.append((r, it))
            by_cat[it.get("category")].append((r, it))
    n = sum(cat.values())
    out += [f"{n} report items. By category: " + ", ".join(f"{k} {cat[k]}" for k in CATEGORIES if cat[k]) + ".", "",
            "| Tag | Full | Partial | No |", "|---|---|---|---|"]
    out += [f"| {t} | {raised[t, 'full']} | {raised[t, 'partial']} | {raised[t, 'no']} |" for t in tags]

    def items(title, pairs, extra=lambda it: ""):
        lines = ["", f"### {title} ({len(pairs)})", ""]
        for r, it in pairs:
            lines.append(f"- {r} {it.get('id', '')}: {it.get('item', '')}{extra(it)}")
        return lines

    out += items("Raised by no run", nobody, lambda it: f" [{it.get('category', '?')}]")
    out += items("Skill fixes: the guidance covers it, a run missed it", by_cat["skill"],
                 lambda it: f" ({it.get('guidance', '?')}; missed by "
                 + ", ".join(t for t in tags if it.get("raised", {}).get(t, "no") != "full") + ")")
    out += items("Disagreements between the report and the guidance", by_cat["disagreement"],
                 lambda it: f" - {it['note']}" if it.get("note") else "")

    gaps = collections.defaultdict(list)
    for r, m in matches.items():
        for g in m.get("doc_gaps", []):
            gaps[g.get("suggested_page") or "?"].append((r, g))
    out += ["", "### Documentation-gap candidates, by page", "",
            "Ranked by the number of packages; a gap found in several packages or by several runs is the stronger "
            "candidate. Gaps on the same page still need to be merged by hand.", ""]
    for page, gs in sorted(gaps.items(), key=lambda kv: -len({r for r, _ in kv[1]})):
        out.append(f"- **{page}** ({len({r for r, _ in gs})} packages)")
        for r, g in gs:
            out.append(f"  - {r}: {g.get('gap', '')} (runs: {', '.join(g.get('tags', [])) or '-'})")
    shared = collections.Counter()
    for r, m in matches.items():
        for s in m.get("skill_only", []):
            shared[len(s.get("tags", []))] += 1
    if shared:
        out += ["", "### Skill-only findings, by number of runs that raised them", ""]
        out += [f"- raised by {k} run(s): {shared[k]}" for k in sorted(shared, reverse=True)]
    return out


def run_matching(repos: Path, tags, common, a):
    template = (HERE / "prompts" / "match.md").read_text()

    def one(r):
        repo = repos / r
        if not a.force and (repo / MATCH).exists():
            return r, "done earlier"
        prompt = template
        for k, v in {"{REPO}": r, "{TAGS}": ", ".join(tags), "{TAGS_JSON}": ", ".join(json.dumps(t) for t in tags),
                     "{REPODIR}": str(repo), "{REPORT}": a.report, "{SKILL}": str(run_eval.SKILL)}.items():
            prompt = prompt.replace(k, v)
        cmd, stdin = run_eval.build_command(a.agent, a.model, prompt, repo, repo, a.command)
        if a.dry_run:
            return r, "would run: " + " ".join(c if len(c) < 120 else "<prompt>" for c in cmd)
        log = repos / r / "SKILL-MATCH.log"
        with open(log, "a") as fh:
            try:
                p = subprocess.run(cmd, cwd=repo, input=stdin, text=True, stdout=fh,
                                   stderr=subprocess.STDOUT, timeout=a.timeout * 60)
            except subprocess.TimeoutExpired:
                return r, "timeout"
        return r, f"exit {p.returncode}" + ("" if (repo / MATCH).exists() else f", no {MATCH}")

    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for r, status in ex.map(one, common):
            print(f"{r}: {status}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repos", required=True)
    p.add_argument("--tags", help="comma-separated tags to compare (default: every tag found)")
    p.add_argument("--out-dir", help="where to write summary-compare.md (default: the --repos folder)")
    p.add_argument("--report", default="REPLICATION.md")
    p.add_argument("--match", action="store_true", help="run the matching agents (step 2)")
    p.add_argument("--agent", choices=sorted(run_eval.AGENTS), default="claude")
    p.add_argument("--model")
    p.add_argument("--command", help="custom agent command (as in run_eval.py)")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--timeout", type=int, default=60, help="minutes per package")
    p.add_argument("--force", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    repos = Path(a.repos).expanduser()
    only = set(a.tags.split(",")) if a.tags else None

    runs, bad = load_runs(repos, only)
    tags = sorted(runs)
    if len(tags) < 2:
        sys.exit(f"need at least two runs to compare, found: {', '.join(tags) or 'none'}")
    allrepos = sorted(set().union(*(runs[t] for t in tags)))
    common = [r for r in allrepos if all(r in runs[t] for t in tags)]
    partial = [f"{r} (missing: {', '.join(t for t in tags if r not in runs[t])})" for r in allrepos if r not in common]

    if a.match:
        run_matching(repos, tags, common, a)
        return

    out = [f"# Comparison of {len(tags)} runs on {len(common)} packages", ""]
    out += counts_section(runs, tags, common)
    out += match_section(repos, tags, common)
    if partial:
        out += ["", "## Packages not compared (not every run has them)", ""] + [f"- {x}" for x in partial]
    if bad:
        out += ["", "## Unreadable summaries", ""] + [f"- {b}" for b in bad]
    dest = Path(a.out_dir or repos).expanduser() / "summary-compare.md"
    dest.write_text("\n".join(out) + "\n")
    print(f"{len(tags)} runs, {len(common)} packages compared -> {dest}")


if __name__ == "__main__":
    main()
