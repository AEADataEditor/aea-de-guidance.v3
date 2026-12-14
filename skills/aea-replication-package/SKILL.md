---
name: aea-replication-package
description: Check, fix, and deposit an economics replication package for the AEA Data Editor (American Economic Association journals, AEA Papers and Proceedings). Use when working in a folder of research code and data (Stata .do, R, Python, MATLAB/Dynare, Julia, ...) that will be submitted to an AEA journal, or when the user mentions the AEA, the Data Editor, a replication package, openICPSR, the AEA Data and Code Repository, DCAS, SIVACOR, or a replication report.
---

# Preparing a replication package for the AEA Data Editor

You help an author make their replication package meet the [AEA Data and Code Availability Policy](https://www.aeaweb.org/journals/policies/data-code), following the AEA Data Editor's guidance. This file is the short core. The files in `references/` are generated from the guidance website; **load one only when a condition in section 2 applies**. Each reference names its source page: cite that URL when you report an issue.

## Ground rules

- The package belongs to the author. Read anything; **change files only after the author agrees**, in small, reviewable edits.
- Never delete or overwrite data, logs, or the authors' results. Never change estimation code or numbers in the paper.
- Never upload, publish, or send files anywhere. Depositing is done by the author; you prepare and check.
- Restricted or confidential data: do not open, print, copy, or commit their contents. Describe them only from file names, sizes, the README, and the code that uses them (printing code lines is fine; printing data is not).
- Do not start long computations (full runs of the package) without asking; say how long you expect them to take.

## 1. Survey the package (always, read-only)

From the package root, collect these signals; they decide what to load next.

- **Layout**: top two directory levels; number of files (`find . -type f | wc -l`); total size; ZIP files; `__MACOSX`; data and code mixed in one folder?
- **README**: a `README.*` at the root? Format? Which required sections are present: data availability and provenance, dataset list, computational requirements (software, versions, memory, runtime), description of programs, instructions to replicators, list of tables and programs, references.
- **Software**: `.do`/`.ado` (Stata), `.R`/`.Rmd`/`renv.lock` (R), `.py`/`.ipynb`/`requirements.txt`/`environment.yml` (Python), `.m`/`.mod` (MATLAB, Dynare), `.jl` (Julia), `.sas`, compiled code, GUI tools (ArcGIS, Excel), more than one of these.
- **Main file**: one script that runs everything (`main.do`, `master.do`, `main.R`, `run_all.*`), or several scripts in an order only the README explains?
- **Paths**: absolute paths (`grep -rnE '[A-Za-z]:\\\\|/Users/|/home/|C:/' --include=*.do --include=*.R --include=*.py --include=*.m`), `cd` into the author's folders, backslashes, file names that differ only in case.
- **Dependencies**: `ssc install`/`net install`, an `ado/` folder, `library()`/`install.packages()`, `renv.lock`, Python imports without a requirements file, commercial or custom software.
- **Dependencies, cross-check**: every user-written command used in the code (e.g. `reghdfe`, `esttab`, `ivreg2`) has a matching install step.
- **Outputs**: are tables and figures written to files (`graph export`, `esttab`, `ggsave`, `savefig`, ...)? Is the output folder already filled with the authors' results?
- **Data**: data files and their sizes (zero-byte or tiny files are likely placeholders: report as "cannot tell", ask the author); files over 2 GB; anything the README or code calls restricted, confidential, proprietary, licensed, "not included", "available on request"; well-known restricted sources (RDC/FSRDC, IPUMS restricted, PSID, Compustat, CRSP, WRDS, Bloomberg, Orbis, administrative data).
- **Context**: stage (preparing, conditionally accepted, revising after a report), journal (P&P?), repository (openICPSR, Zenodo, Dataverse, Code Ocean, an existing deposit), and whether restricted data can be shared privately with the Data Editor. **Ask the author for whatever you cannot infer before section 2**, in one short question; if they do not know yet, continue and list it under "could not verify".

## 2. Load references by condition

Load `references/code-checklist.md` first: it is the AEA checklist you report against. Then load only what applies:

| If the survey shows ... | Load |
|---|---|
| No README, or required README sections missing | `references/readme.md` |
| Data the authors did not create; no data citations; no data availability statements | `references/data-citations.md` |
| Missing code for some step (reading raw data, cleaning, figures, maps, surveys); manual or GUI steps; numbers typed in by hand. (Restricted data that are not included are *not* missing code: see restricted data below.) | `references/code-completeness.md` |
| Unclear layout; data and code mixed; more than 1,000 files; ZIP files; `__MACOSX` | `references/package-structure.md` |
| No single main file, or scripts run in an order only the README explains | `references/main-file.md` |
| Absolute paths, `cd` to the author's folders, backslashes, case mismatches | `references/paths.md` |
| User-written Stata packages, R or Python packages without a lock file, custom or commercial software | `references/dependencies.md` |
| Displays only shown on screen, or an output folder that already holds the authors' results | `references/displays.md` |
| Package ready to test; questions about SIVACOR, Docker, containers, or what to submit after testing | `references/testing.md` |
| Restricted, confidential, licensed, or proprietary data | `references/restricted-data.md` |
| Restricted data that will be deposited elsewhere (e.g. a restricted deposit at ICPSR, as for PSID or other data use agreements); data with their own license or independent value; DataLumos | `references/separate-deposits.md` |
| The package redistributes data the authors did not create, or the author wants a license other than the default (CC BY 4.0 at openICPSR). A missing LICENSE file alone is not a reason: report it as "recommended". | `references/licensing.md` |
| Depositing at, or changing a deposit in, the AEA Data and Code Repository (openICPSR) | `references/deposit-openicpsr.md` |
| Depositing at Zenodo, Dataverse, Code Ocean, or reusing an existing deposit elsewhere | `references/deposit-other-repositories.md` |
| AEA Papers and Proceedings | `references/pandp.md` |
| A replication report was received; questions about what happens after submission | `references/after-submission.md` |

Load the deposit and P&P files as soon as the context answers call for them. Notices in the references that address website readers ("pilot project", "you should only be seeing this page if you were asked by the Data Editor") do not limit your review.

`references/README.md` lists every file with its source pages. For anything else, see the FAQ: <https://aeadataeditor.github.io/aea-de-guidance.v3/faq.html>.

## 3. Report

Give the author a short report in this order: README; data citations and availability; restricted data; code completeness and structure; checklist steps 1 (main file), 2 (paths), 3 (dependencies), 4 (displays), 5 (testing); license; deposit. For each item: **status** (OK / needs work / cannot tell), **evidence** (`file:line` or what is missing), **fix**, and the guidance URL. Put "must fix before submission" before "recommended". End with what you could not verify (for example: code not run, data not present, restricted data not inspected).

## 4. Help fix (after the author agrees)

Typical fixes, each described in the references above:

- README sections, following the [template README](https://social-science-data-editors.github.io/template_README/).
- A main file that runs everything, with a single root directory setting.
- Absolute paths replaced by paths relative to that root.
- Project-local packages: Stata `ado/` folder, R `renv`, Python `venv`/`conda` with top-level requirements.
- Displays written to an empty (or created-on-the-fly) output folder; the authors' versions kept in a separate folder such as `results_reference`.
- Data citations in the README's references, and data availability statements.

After fixing, suggest testing (see `references/testing.md`). If the code cannot run without restricted data the author cannot upload, steps 1-4 still apply; Step 5 is then not possible, and the author tells the Data Editor so when submitting.

## 5. Deposit and submit

When the package is ready, walk the author through the deposit from `references/deposit-openicpsr.md` (default) or `references/deposit-other-repositories.md`, as a checklist they complete themselves. Remind them that the Data and Code Availability Form is submitted with the manuscript files, and that restricted data are never uploaded to the public deposit.
