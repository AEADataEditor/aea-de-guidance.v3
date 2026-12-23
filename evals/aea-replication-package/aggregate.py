#!/usr/bin/env python3
"""Add up the SKILL-SUMMARY-<tag>.json files written by run_eval.py agents.

  python3 -I aggregate.py --repos ~/Workspace/Bitbucket/TODAY              # one summary per tag found
  python3 -I aggregate.py --repos ~/Workspace/Bitbucket/TODAY --tag codex-astra

Writes summary-<tag>.md (in --out-dir, default: the --repos folder, so that results
about authors' packages stay out of this public repository) for each run: the
agent details (harness and version, model, dates, tokens), a per-package table
and totals, the reasons for missed report items, the documentation gaps, and the
problems with the skill. Tokens: the total includes cached input re-read on every
turn, which dominates; output tokens are in parentheses.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

REASONS = ["skill-missed", "not-in-guidance", "needs-code-run", "needs-manuscript",
           "needs-deposit-metadata", "other"]
NAME = re.compile(r"^SKILL-SUMMARY-(.+)\.json$")


def tokens(r):
    tk = (r.get("agent") or {}).get("tokens")
    fr = (tk.get("final_run") or {}) if isinstance(tk, dict) else {}
    return fr.get("total"), fr.get("output")


def agent_lines(rows):
    """The distinct agent settings of a run (usually one)."""
    keys = ("harness", "harness_version", "model", "command")
    seen = collections.Counter()
    dates = sorted({(r.get("agent") or {}).get("date") for r in rows} - {None})
    for r in rows:
        ag = dict(r.get("agent") or {})
        if ag.get("command") and r.get("repo"):   # the same command, run in each package's folder
            ag["command"] = re.sub(r"\S*" + re.escape(r["repo"]) + r"\S*", "<repo>", ag["command"])
        seen[tuple(ag.get(k) for k in keys)] += 1
    out = []
    for vals, n in seen.most_common():
        d = dict(zip(keys, vals))
        out.append(f"- Harness: {d['harness'] or '?'}" + (f" ({d['harness_version']})" if d["harness_version"] else "")
                   + f"; model: {d['model'] or '?'}; packages: {n}")
        if d["command"]:
            out.append(f"  - Command: `{d['command']}`")
    if dates:
        out.append(f"- Dates: {dates[0]}" + (f" to {dates[-1]}" if len(dates) > 1 else ""))
    return out


def summarize(tag, rows, bad):
    out = [f"# Skill evaluation: {tag}", "", *agent_lines(rows), "",
           "| Package | Tokens: total (output) | Report items | Also raised by skill | Skill only (confirmed) | Report only |",
           "|---|---|---|---|---|---|"]
    tot, reasons = collections.Counter(), collections.Counter()
    for r in rows:
        so, do = r.get("skill_only", []), r.get("draft_only", [])
        conf = sum(x.get("confidence") == "confirmed" for x in so)
        total, outp = tokens(r)
        for x in do:
            reasons[x.get("reason", "other")] += 1
        tot.update(items=r.get("draft_action_items", 0), agreed=r.get("agreed", 0), so=len(so),
                   conf=conf, do=len(do), tokens=total or 0, out_tokens=outp or 0)
        out.append(f"| {r.get('repo')} | {f'{total:,} ({outp:,})' if total else '-'} | "
                   f"{r.get('draft_action_items', 0)} | {r.get('agreed', 0)} | {len(so)} ({conf}) | {len(do)} |")
    share = f" ({100 * tot['agreed'] // tot['items']}%)" if tot["items"] else ""
    tok = f"{tot['tokens']:,} ({tot['out_tokens']:,})" if tot["tokens"] else "-"
    out.append(f"| **{len(rows)} packages** | {tok} | {tot['items']} | {tot['agreed']}{share} | "
               f"{tot['so']} ({tot['conf']}) | {tot['do']} |")
    out += ["", "## Why the skill did not raise report items", ""]
    out += [f"- {k}: {reasons[k]}" for k in REASONS if reasons[k]]
    for title, key, filt in [("Report items the skill missed", "draft_only", ("skill-missed", "not-in-guidance")),
                             ("Documentation gaps", "doc_gaps", None),
                             ("Problems with the skill", "skill_problems", None)]:
        out += ["", f"## {title}", ""]
        for r in rows:
            for x in r.get(key, []):
                if filt is None:
                    out.append(f"- {r.get('repo')}: {x}")
                elif x.get("reason") in filt:
                    note = f" - {x['note']}" if x.get("note") else ""
                    out.append(f"- {r.get('repo')} ({x['reason']}): {x.get('item')}{note}")
    if bad:
        out += ["", "## Unreadable summaries", ""] + [f"- {b}" for b in bad]
    return "\n".join(out) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repos", required=True)
    p.add_argument("--tag", help="only this run (default: every tag found)")
    p.add_argument("--out-dir", help="where to write summary-<tag>.md (default: the --repos folder)")
    a = p.parse_args()
    a.out_dir = a.out_dir or a.repos

    runs = collections.defaultdict(lambda: ([], []))
    for f in sorted(Path(a.repos).expanduser().glob("aearep-*/SKILL-SUMMARY-*.json")):
        tag = NAME.match(f.name).group(1)
        if a.tag and tag != a.tag:
            continue
        try:
            runs[tag][0].append(json.loads(f.read_text()))
        except (json.JSONDecodeError, OSError) as e:
            runs[tag][1].append(f"{f.parent.name}: {e}")
    if not runs:
        sys.exit("no SKILL-SUMMARY-<tag>.json found")
    for tag, (rows, bad) in sorted(runs.items()):
        dest = Path(a.out_dir).expanduser() / f"summary-{tag}.md"
        dest.write_text(summarize(tag, rows, bad))
        print(f"{tag}: {len(rows)} packages{f', {len(bad)} unreadable' if bad else ''} -> {dest}")


if __name__ == "__main__":
    main()
