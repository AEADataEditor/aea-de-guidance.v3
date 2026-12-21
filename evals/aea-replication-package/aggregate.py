#!/usr/bin/env python3
"""Add up SKILL-SUMMARY.json files written by run_eval.py agents.

  python3 -I aggregate.py --repos ~/Workspace/Bitbucket/TODAY [--out summary.md]

Prints a per-package table and totals (tokens: the total includes cached input
re-read on every turn, which dominates; output tokens in parentheses), the reasons for missed report items, the
documentation gaps, and the problems with the skill, all as Markdown.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

REASONS = ["skill-missed", "not-in-guidance", "needs-code-run", "needs-manuscript",
           "needs-deposit-metadata", "other"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repos", required=True)
    p.add_argument("--out", help="write Markdown here instead of stdout")
    a = p.parse_args()

    rows, bad = [], []
    for f in sorted(Path(a.repos).expanduser().glob("aearep-*/SKILL-SUMMARY.json")):
        try:
            rows.append(json.loads(f.read_text()))
        except (json.JSONDecodeError, OSError) as e:
            bad.append(f"{f.parent.name}: {e}")
    if not rows:
        sys.exit("no SKILL-SUMMARY.json found")

    out = ["# Skill evaluation summary", "",
           "| Package | Agent (model) | Tokens: total (output) | Report items | Also raised by skill | Skill only (confirmed) | Report only |",
           "|---|---|---|---|---|---|---|"]
    tot = collections.Counter()
    reasons = collections.Counter()
    for r in rows:
        so, do = r.get("skill_only", []), r.get("draft_only", [])
        conf = sum(x.get("confidence") == "confirmed" for x in so)
        for x in do:
            reasons[x.get("reason", "other")] += 1
        tot.update(items=r.get("draft_action_items", 0), agreed=r.get("agreed", 0),
                   so=len(so), conf=conf, do=len(do))
        ag = r.get("agent") or {}
        tk = ag.get("tokens") or {}
        fr = (tk.get("final_run") or {}) if isinstance(tk, dict) else {}
        total, outp = fr.get("total"), fr.get("output")
        tot.update(tokens=total or 0, out_tokens=outp or 0)
        out.append(f"| {r.get('repo')} | {ag.get('model', '?')} | {f'{total:,} ({outp:,})' if total else '-'} | {r.get('draft_action_items', 0)} | {r.get('agreed', 0)} | "
                   f"{len(so)} ({conf}) | {len(do)} |")
    share = f" ({100 * tot['agreed'] // tot['items']}%)" if tot["items"] else ""
    out.append(f"| **{len(rows)} packages** | | {tot['tokens']:,} ({tot['out_tokens']:,}) | {tot['items']} | {tot['agreed']}{share} | "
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
                    out.append(f"- {r.get('repo')} ({x['reason']}): {x.get('item')} {('- ' + x['note']) if x.get('note') else ''}")
    if bad:
        out += ["", "## Unreadable summaries", ""] + [f"- {b}" for b in bad]
    text = "\n".join(out) + "\n"
    if a.out:
        Path(a.out).write_text(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
