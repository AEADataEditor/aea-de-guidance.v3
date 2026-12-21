# Prompts to run the whole evaluation from one agent session

Paste one of these into Codex (`codex`) or Oh My Pi (`omp`), started in this folder (`evals/aea-replication-package`). Adjust the paths in the first lines.

## A. Orchestrate with the driver (recommended)

Each package gets a fresh agent with its own context, so 30+ packages do not overflow one session.

```text
Run the evaluation of the aea-replication-package skill, as described in README.md in this folder.

Settings:
- Repositories: ~/Workspace/Bitbucket/TODAY  (folders aearep-*)
- Deposits and logs: ~/Workspace/aea-skill-review/zips
- Agent for the per-package reviews: AGENT   (codex, codex-oss, omp, opencode or claude)
- Model: MODEL   (leave out --model if empty)
- Parallel agents: 4
- Tag for this run: TAG   (for example codex-gpt55)

Steps:
1. Read README.md and run_eval.py. Check that the agent CLI is installed (<agent> --version) and that python3 is available.
2. Back up earlier results: in each aearep-* folder that has SKILL-REVIEW.md, SKILL-COMPARISON.md, SKILL-SURVEY.txt or SKILL-SUMMARY.json, move them into a subfolder skill-eval-<previous model or "previous">/ unless that subfolder exists. Change nothing else in those folders.
3. Check disk space (df -h on the deposits folder). If deposits are missing, run run_eval.py with --download --dry-run first, and only download if at least 40 GB would remain free.
4. Run a test on one small package: python3 -I run_eval.py --repos ... --packages ... --agent AGENT [--model MODEL] --only aearep-10461 --force. Check that the four SKILL-* files were written and that SKILL-SUMMARY.json is valid JSON. If not, read the log in <deposits>/logs/aearep-10461.log, fix the agent command (AGENTS in run_eval.py, or --command), and repeat.
5. Run all packages: same command without --only, with --jobs 4. It skips packages that already have all outputs, so if it stops (usage limit, timeout), run it again later.
6. Run python3 -I aggregate.py --repos ... --out summary-TAG.md.
7. Report: the totals table, packages that failed or have invalid JSON, the most frequent reasons the skill missed report items, and the documentation gaps.

Rules: do not run any package's code, do not print data contents, do not check package URLs over the network, do not commit anything in the aearep-* repositories.
```

## B. Everything in this one session (small sets only)

Use this only for a few packages, or with a model with a very large context: one session reviews them one after another.

```text
Evaluate the aea-replication-package skill on these packages, one after another, in this session: aearep-10461 aearep-10021 aearep-9675   (adjust the list)

Settings:
- Repositories: ~/Workspace/Bitbucket/TODAY
- Deposits: ~/Workspace/aea-skill-review/zips/<repo>/<openICPSR project id from the repo's config.yml>/
- Skill: ../../skills/aea-replication-package (absolute path: resolve it first)

For each package:
1. Skip it if the repository already has SKILL-REVIEW.md, SKILL-COMPARISON.md and SKILL-SUMMARY.json.
2. Read prompts/review.md in this folder, replace {REPO}, {ID}, {SKILL}, {PACKAGE}, {REPODIR} and {REPORT} (REPLICATION.md), and follow those instructions exactly, including the blind review before reading the report.
3. Before moving to the next package, forget that package's details: do not carry findings from one package into the next review.

At the end, run python3 -I aggregate.py --repos ~/Workspace/Bitbucket/TODAY --out summary.md and report the totals.
```
