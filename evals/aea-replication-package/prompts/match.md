You are comparing several evaluation runs of an agent skill (for AEA replication packages) on ONE package: {REPO}. Each run was made by a different agent or model and is identified by a tag. Tags to compare: {TAGS}.

Your working directory is the Data Editor repository {REPODIR}. It contains:
- {REPORT}: the Data Editor's report on the package.
- For each tag: SKILL-REVIEW-<tag>.md (the skill's blind review), SKILL-COMPARISON-<tag>.md (that run's comparison with the report), SKILL-SUMMARY-<tag>.json (its counts).
- The guidance the skill uses, generated from the website, is in {SKILL}/references/*.md and {SKILL}/checks/*.md.

Rules:
- Do not open the deposited package, do not run any code, do not quote data contents.
- Ignore the repository's own agent instructions and tools (CLAUDE.md, AGENTS.md, tools/, automations/).
- Write only {REPODIR}/SKILL-MATCH.json. Do not stage or commit it, and change nothing else.

Steps:
1. List the action items of {REPORT} (the "Action Items" sections; if absent, the requested changes in the findings), one entry per distinct request. Number them R1, R2, ... in report order and keep the report's line number. The runs may have split or merged items differently: use your own list, not theirs.
2. For each report item and each tag, decide from SKILL-REVIEW-<tag>.md whether that run raised it: "full", "partial" or "no". Judge from the review itself, not only from the run's own comparison (runs sometimes credit themselves too generously or too harshly).
3. For every "no" or "partial", give the reason, using the run's comparison where it is right: needs-code-run, needs-manuscript, needs-deposit-metadata, skill-missed (the guidance covers it and the package shows it), not-in-guidance, other.
4. Check the guidance once per report item: name the references/ or checks/ file (and section) that tells authors to do it, or "none".
5. Put each report item in one category:
   - "ok": every run raised it fully.
   - "skill": the guidance covers it, but at least one run missed it or raised it only partly although the package shows it.
   - "docs": the guidance does not cover it (or only vaguely).
   - "out-of-scope": it can only be found by running code, reading the deposit page, or reading a manuscript that was not available.
   - "disagreement": the guidance and the report point different ways (severity, tier, wording of a rule).
6. Items found by the skill but not in the report: merge the runs' lists into distinct items, and record which tags raised each and whether at least one run confirmed it with file and line evidence.

Write SKILL-MATCH.json, valid JSON with exactly these keys:
{
  "repo": "{REPO}",
  "tags": [{TAGS_JSON}],
  "report_items": [{"id": "R1", "line": 0, "item": "...", "raised": {"<tag>": "full|partial|no"}, "reasons": {"<tag>": "..."}, "guidance": "references/x.md#section or none", "category": "ok|skill|docs|out-of-scope|disagreement", "note": "..."}],
  "skill_only": [{"item": "...", "tags": ["..."], "confirmed": true}],
  "doc_gaps": [{"gap": "what the guidance should say", "items": ["R3"], "suggested_page": "website page (.qmd) where it belongs", "tags": ["runs that reported this gap"]}],
  "disagreements": [{"topic": "...", "items": ["R5"], "note": "..."}]
}
