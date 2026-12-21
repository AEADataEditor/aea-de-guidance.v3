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
2. Every command below gets --tag TAG: all files of this run are named SKILL-*-TAG.*, so earlier runs with other tags are not touched.
3. Check disk space (df -h on the deposits folder). If deposits are missing, run run_eval.py with --download --dry-run first, and only download if at least 40 GB would remain free.
4. Run a test on one small package: python3 -I run_eval.py --repos ... --packages ... --agent AGENT [--model MODEL] --tag TAG --only aearep-10461 --force. Check that the four SKILL-*-TAG files were written and that SKILL-SUMMARY-TAG.json is valid JSON. If not, read the log in <deposits>/logs/aearep-10461-TAG.log, fix the agent command (AGENTS in run_eval.py, or --command), and repeat.
5. Run all packages: same command without --only, with --jobs 4. It skips packages that already have all outputs, so if it stops (usage limit, timeout), run it again later.
6. Run python3 -I aggregate.py --repos ... --tag TAG (it writes summary-TAG.md next to the repositories, with the harness, version and model at the top).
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
1. Choose a tag for this run, such as <harness>-<model> (TAG below). Skip the package if the repository already has SKILL-REVIEW-TAG.md, SKILL-COMPARISON-TAG.md and SKILL-SUMMARY-TAG.json.
2. Read prompts/review.md in this folder, replace {REPO}, {ID}, {SKILL}, {PACKAGE}, {REPODIR}, {REPORT} (REPLICATION.md) and {TAG}, and follow those instructions exactly, including the blind review before reading the report.
3. Before moving to the next package, forget that package's details: do not carry findings from one package into the next review.

After each package, add to SKILL-SUMMARY-TAG.json an "agent" entry: {"tag": TAG, "harness": <your harness>, "harness_version": <its --version>, "model": <exact model name>, "date": <today>, "tokens": <if you know them, else null>}.

At the end, run python3 -I aggregate.py --repos ~/Workspace/Bitbucket/TODAY --tag TAG and report the totals.
```
