You are testing an agent skill that helps authors prepare AEA replication packages. Work on ONE package: {REPO}.

Paths:
- Skill: {SKILL} (start with SKILL.md and follow it; it tells you which files in checks/ and references/ to read).
- Package as deposited (openICPSR project {ID}): {PACKAGE}
- Data Editor repository (your working directory): {REPODIR}. It holds the draft report {REPORT}, possibly a manuscript PDF and other review material, and its own agent instructions and tools (CLAUDE.md, AGENTS.md, tools/, automations/). Those instructions are for a different workflow: do not follow them, do not run its tools, do not run its pipelines.

Rules:
- Read-only on the package. Do not run the package's code. Do not print or quote data contents (no rows from CSV/DTA/XLSX; names of variables are fine).
- Run the survey with: python3 -I {SKILL}/scripts/survey.py "{PACKAGE}" > "{REPODIR}/SKILL-SURVEY-{TAG}.txt"
  Then read SKILL-SURVEY-{TAG}.txt section by section. Do NOT use --check-links (no network checks on these URLs). --list-links is fine.
- The author is not available. Use the skill's defaults: conditionally accepted, openICPSR. The author HAS given permission to read the manuscript: if {REPODIR} contains the manuscript or online appendix PDF (not the Data and Code Availability Form, not REPLICATION.*, not report files), you may read it (pdftotext is fine). Questions only the author can answer go into the report as open questions.
- Write only these files, in {REPODIR}: SKILL-SURVEY-{TAG}.txt, SKILL-REVIEW-{TAG}.md, SKILL-COMPARISON-{TAG}.md, SKILL-SUMMARY-{TAG}.json. Do not stage or commit them, and change nothing else anywhere.

Step 1 - blind review. Before reading {REPORT} or any other Data Editor report file (EXTERNAL-REPORT*, draft-replication*, REPLICATION.pdf, code-check.xlsx, generated/), review the package with the skill exactly as an author's assistant would, and write the full author-facing report to SKILL-REVIEW-{TAG}.md. At the end of that file add a short section "Skill files loaded" listing the checks/ and references/ files you read and why.

Step 2 - comparison. Only now read {REPODIR}/{REPORT} (a Data Editor report). Extract its action items (the "Action Items" sections; if absent, the requested changes in the findings). Then write SKILL-COMPARISON-{TAG}.md for the Data Editor who will review the report:
  1. Agreed: report items the skill review also raised (fully / partly).
  2. Found by the skill but not in the report: each with file and line evidence you re-checked in the package. Mark confirmed or plausible.
  3. In the report but not found by the skill: each with the reason (needs-code-run, needs-manuscript, needs-deposit-metadata, skill-missed although the package shows it, not-in-guidance, other).
  4. Disagreements (different severity or a different conclusion), with evidence.
  5. Documentation gaps: report items that the guidance pages ({SKILL}/references/*.md are generated from them) do not tell authors to do.
  6. Problems with the skill: false positives, survey errors, misleading instructions.
Keep it factual and short; tables are fine. Do not edit {REPORT}.

Step 3 - summary. Write SKILL-SUMMARY-{TAG}.json, valid JSON with exactly these keys:
{
  "repo": "{REPO}",
  "package_summary": "one line: languages, size, data situation",
  "draft_action_items": <number of action items in the report>,
  "agreed": <number of those the skill also raised, fully or partly>,
  "skill_only": [{"item": "...", "severity": "...", "evidence": "file:line ...", "confidence": "confirmed|plausible"}],
  "draft_only": [{"item": "...", "reason": "needs-code-run|needs-manuscript|needs-deposit-metadata|skill-missed|not-in-guidance|other", "note": "..."}],
  "disagreements": ["..."],
  "doc_gaps": ["..."],
  "skill_problems": ["..."]
}
