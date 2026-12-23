You are adding evaluation runs to an existing comparison of an agent skill (for AEA replication packages) on ONE package: {REPO}. Runs to add (tags): {NEWTAGS}. Runs already compared: {OLDTAGS}.

Your working directory is the Data Editor repository {REPODIR}. It contains:
- SKILL-MATCH.json: the existing comparison. Its "report_items" list (R1, R2, ...) is the fixed list of the report's action items.
- {REPORT}: the Data Editor's report, if you need to re-read an item.
- For each tag to add: SKILL-REVIEW-<tag>.md (the skill's blind review), SKILL-COMPARISON-<tag>.md (that run's comparison with the report).
- The guidance the skill uses is in {SKILL}/references/*.md and {SKILL}/checks/*.md.

Rules:
- Do not open the deposited package, do not run any code, do not quote data contents.
- Ignore the repository's own agent instructions and tools (CLAUDE.md, AGENTS.md, tools/, automations/).
- Change only SKILL-MATCH.json. Do not stage or commit it, and change nothing else.

Steps:
1. Keep every report item, its id, line, item text and guidance as they are. Do not add, split, merge or renumber items. Do not change the judgments already recorded for {OLDTAGS}.
2. For each report item and each tag to add, decide from SKILL-REVIEW-<tag>.md whether that run raised it: "full", "partial" or "no". Judge from the review itself, not only from the run's own comparison. Add it to "raised"; for "no" or "partial", add the reason to "reasons" (needs-code-run, needs-manuscript, needs-deposit-metadata, skill-missed, not-in-guidance, other).
3. Update "category" where the new runs change it: "ok" only if every run (old and new) raised the item fully; an item where the guidance covers it and a new run missed it becomes "skill" (unless it is "docs", "out-of-scope" or "disagreement", which do not depend on the runs).
4. "skill_only": add each new tag to the existing entries it also raised; add new entries for findings no earlier run raised, with "confirmed" true only if the run gives file and line evidence.
5. "doc_gaps": add each new tag to gaps it also reported; add new gaps in the same form.
6. Add the new tags to "tags".

Write SKILL-MATCH.json back, valid JSON with the same keys as before.
