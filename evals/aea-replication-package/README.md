# Evaluating the `aea-replication-package` skill

This folder re-runs the evaluation used to test the [agent skill](../../skills/aea-replication-package/) against Data Editor reports. It works with Claude Code, OpenAI Codex, OpenCode, or any agent that can be started from the command line, including agents running open-weights models.

For each Data Editor repository (`aearep-NNNN`), one agent:

1. **Reviews the deposited package blind**, with the skill, as an author's assistant would, and writes `SKILL-REVIEW-<tag>.md`. It may read the manuscript PDF in the repository, as if the author had allowed it, but not the Data Editor's report.
2. **Compares** its review with the Data Editor's report (`REPLICATION.md` by default) and writes `SKILL-COMPARISON-<tag>.md`: items both found, items only the skill found (with file and line evidence), report items the skill missed (with the reason), disagreements, documentation gaps, and problems with the skill.
3. Writes **`SKILL-SUMMARY-<tag>.json`**, which `aggregate.py` adds up into `summary-<tag>.md`. `run_eval.py` adds an `agent` entry to it: the tag, the harness and its version, the model, the date, and the command. Token counts are added where the harness reports them (the first run's counts come from the Claude Code transcripts).

Every run has a **tag**, which is part of all its file names, so runs with different harnesses or models sit side by side in the same repository and never overwrite each other. The tag defaults to `<agent>-<model>` (for example `codex-astra`), or set it with `--tag`. The first run is tagged `claude-opus-5-5`.

The files are written into each repository and left untracked. The agent is told not to run the package's code, not to quote data contents, and not to check links over the network.

## Files

| File | Purpose |
|---|---|
| `prompts/review.md` | The instructions each agent receives. Placeholders (`{REPO}`, `{PACKAGE}`, ...) are filled in by `run_eval.py`. Usable on its own with any agent. |
| `run_eval.py` | Runs one agent per repository, in parallel, and skips repositories already done (so it can be re-run after an interruption or a usage limit). Optionally downloads the deposits first. Python 3.8+, standard library only. |
| `aggregate.py` | Adds up each run's `SKILL-SUMMARY-<tag>.json` files into `summary-<tag>.md`, with the harness, version and model at the top. |
| `compare.py`, `prompts/match.md`, `prompts/match-add.md` | Compare runs (tags) on the same packages: counts side by side without agents; then one matching agent per package lines up the report's action items with each run (`SKILL-MATCH.json`), and the summary ranks skill fixes, documentation-gap candidates and disagreements. Writes `summary-compare.md` next to the repositories. |
| `prompts/run-all.md` | Prompts to paste into Codex or Oh My Pi to run the whole evaluation from one session. |

## Requirements

- One folder holding the `aearep-*` repositories. Each has `config.yml` with `openicpsr: <project id>`, the report to compare with, and `tools/download_openicpsr-private.py`.
- Enough disk space for the deposits, in `aea-skill-review/zips/` at the top of this repository (the default of `--packages`; the folder is ignored by git). Keeping them inside the repository lets an agent started here (for instance Codex in its sandbox) read them without asking for permission each time.
- Deposits include the data and can be large: the 32 packages of the first run took 137 GB.
- For `--download`: openICPSR credentials in `ICPSR_EMAIL` and `ICPSR_PASS` (and `ICPSR_TOKEN` if needed), and Python with `requests` and `pyyaml` for the downloader.
- The agent CLI, logged in or configured with a model.

## Running

```bash
cd evals/aea-replication-package

# 1. Download the deposits (one at a time; stops when less than 40 GB would remain free)
python3 -I run_eval.py --repos ~/Workspace/Bitbucket/TODAY --download --dry-run

# 2. Run the agents (here: Codex, 4 at a time)
python3 -I run_eval.py --repos ~/Workspace/Bitbucket/TODAY --agent codex --jobs 4

# 3. Add up the results
python3 -I aggregate.py --repos ~/Workspace/Bitbucket/TODAY     # writes summary-<tag>.md for every run, into the --repos folder
```

Use `--tag` to name the run, `--only aearep-10021 aearep-9126` to run a few packages, `--force` to redo packages that already have this tag's files, `--report <file>` to compare with another report file, `--timeout` (minutes per package, default 60). Logs go to `aea-skill-review/zips/logs/<repo>-<tag>.log`; the download logs are in `aea-skill-review/logs/`. The summaries describe authors' packages: keep them out of this public repository (`aggregate.py` writes them next to the repositories by default).

### Agents

| `--agent` | Command run (prompt on stdin unless noted) | Notes |
|---|---|---|
| `claude` | `claude -p --add-dir <package> --add-dir <skill> --allowedTools ...` | Allows only reading, writing, and the shell commands the review needs. |
| `codex` | `codex exec -s workspace-write --skip-git-repo-check -C <repo> -` | The sandbox lets the agent write only in the repository; it can read the package and the skill. |
| `codex-oss` | `codex exec --oss ...` | Codex with a local open-weights model (Ollama or LM Studio); choose it with `--model`, for example `--model gpt-oss:120b`. |
| `opencode` | `opencode run --model <provider/model> "<prompt>"` | Prompt passed as an argument. Any model OpenCode supports, for example `--model ollama/qwen3-coder`. |
| `omp` | `omp -p --cwd <repo> --add-dir <package> --add-dir <skill> --skill <skill> --no-session --auto-approve "<prompt>"` | Oh My Pi. Any model it is configured for, for example `--model openai/gpt-5.2` or a local model. `--auto-approve` lets it run the survey without prompts; unlike Codex, there is no sandbox, so the prompt's rules are the only limit on writes. |
| custom | `--command "mytool run --cwd {REPODIR} {PROMPT}"` | `{REPODIR}`, `{PACKAGE}`, `{SKILL}` and `{PROMPT}` are filled in; without `{PROMPT}`, the prompt goes on stdin. |

Flags change between releases: check `<agent> --help` for your installed version and adjust `AGENTS` in `run_eval.py` if needed.

### Running by hand

Without the driver, fill the placeholders in `prompts/review.md` and give the text to any agent, started in the repository folder. The agent needs to read the skill folder and the package, run `python3 -I <skill>/scripts/survey.py <package>`, read PDFs (`pdftotext`), and write four files into the repository.

## Comparing runs

```bash
python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY                     # counts of every run, side by side
python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY --tags claude-opus-5-5,codex-gpt63-astra
python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY --match --agent claude --model claude-opus-5-5 --jobs 4
python3 -I compare.py --repos ~/Workspace/Bitbucket/TODAY                     # again: now with the matched items
```

Each run counts a report's action items its own way, so counts alone don't say which items every run missed. The matching step (`--match`, prompt in `prompts/match.md`) has one agent per package list the report's items once, judge from each run's review whether it raised them, and sort each item into a category:

| Category | Meaning | Goes to |
|---|---|---|
| ok | every run raised it | nothing |
| skill | the guidance covers it, a run missed it | the skill's `checks/` files |
| docs | the guidance doesn't cover it | a proposed change to a website page |
| out-of-scope | needs a code run, the deposit page, or the manuscript | the author's checklists |
| disagreement | the guidance and the report point different ways | a decision by the Data Editor |

The agent writes `SKILL-MATCH.json` into each repository; it doesn't open the deposits. Each package is matched against the runs it has at the time. When a run finishes later or a new run is added, run `--match` again: for each package it adds only the runs not yet matched (`prompts/match-add.md`), keeping the existing list of report items, so earlier judgments stay comparable. The summary lists the runs still to be added. `--force` re-matches from scratch. `--emit-prompts DIR` writes the prompts and a `jobs.json` instead of running agents, for use with another orchestrator. The counts in the first part of the summary cover only packages that every compared run has.

## Local models on a llama.cpp server

With omp (or `codex-oss`) against a remote llama.cpp server in router mode, `--unload-server URL` unloads every model loaded on that server before the run starts and again when it ends, so the next run starts with free GPU memory. It is only needed for such a server; without it nothing is unloaded. It unloads models other people or sessions may be using. If the server can't be reached or isn't a llama.cpp router, the run goes on and the log says so.

```bash
R=~/Workspace/Bitbucket/TODAY
python3 -I evals/aea-replication-package/run_eval.py --repos $R --agent omp --model cv-ai/gemma4-e4b --jobs 4 --unload-server http://cv-ai:11434
python3 -I evals/aea-replication-package/run_eval.py --repos $R --agent omp --model cv-ai/gemma4-26b-a4b-it-qat-ctx256k --jobs 1 --unload-server http://cv-ai:11434
```

Check the context size the server loads each model with (`GET <server>/models`, the `--ctx-size` argument). A review needs well over 32k tokens of context; a model loaded with 32k will run out partway through.

## Notes for open-weights models

- The review needs a long context: the skill's core file, two to ten check modules, their references, the survey output, the README, and the report. A context window of at least 128k tokens is advisable. The prompt sends the survey output to `SKILL-SURVEY-<tag>.txt` so the agent can read it in parts.
- Smaller models tend to skip the comparison or write invalid JSON. `aggregate.py` lists unreadable summaries at the end; re-run those packages with `--force --only ...`.
- Compare models on the same packages: give each run its own tag and compare the `summary-<tag>.md` files.

## Variant: packages as originally received

The first tests used repositories whose report had been signed off, and recovered the package as originally received from the repository's history (the commit "Adding code from <project id>"), so that the review saw what the Data Editor first saw. To do the same, check out that commit's package folder into `<packages>/<repo>/<project id>/` (for instance with `git archive <commit> <project id> | tar -x -C <packages>/<repo>/`) and point `--report` to the final report.

## Results of the first run (December 2026, Claude Opus 5.5, 32 packages)

The skill raised 282 of the 370 action items in the draft reports (76%), and found 348 confirmed issues the drafts did not mention. Of the 164 report items it did not raise, 47 were visible in the package (skill missed), 14 were not in the guidance, 35 needed the code to be run, 26 needed the deposit's metadata, 2 needed the manuscript, and 40 had other reasons (standard report text, or a different version of the package). The gaps found led to changes in the guidance and the skill.
