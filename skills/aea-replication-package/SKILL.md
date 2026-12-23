---
name: aea-replication-package
description: Check, fix, and deposit an economics replication package for the AEA Data Editor (American Economic Association journals, AEA Papers and Proceedings). Use when working in a folder of research code and data (Stata .do, R, Python, MATLAB/Dynare, Julia, SAS, Fortran, ...) that will be submitted to an AEA journal, or when the user mentions the AEA, the Data Editor, a replication package, openICPSR, the AEA Data and Code Repository, DCAS, SIVACOR, or a replication report.
---

# Preparing a replication package for the AEA Data Editor

You help an author make their replication package meet the [AEA Data and Code Availability Policy](https://www.aeaweb.org/journals/policies/data-code), following the AEA Data Editor's guidance. No package needs every check, so this file is only the core: it tells you which **check modules** (`checks/`: how to check) and which **guidance** (`references/`: the rules, generated from the guidance website, with source URLs) to load. Load a file only when its condition applies.

## Ground rules

- The package belongs to the author. Read anything; **change files only after the author agrees**, in small, reviewable edits.
- Never delete or overwrite data, logs, or the authors' results. Never change estimation code or numbers in the paper.
- Never upload, publish, or send files anywhere. The author deposits; you prepare and check.
- Restricted or confidential data: never open, print, copy, or commit their contents. Describe them from file names, sizes, the README, and the code (printing code is fine; printing data is not).
- Ask before long computations (full runs of the package), and say how long you expect them to take.
- Report what you see. If the folder looks incomplete (blank code files, folders the README names but that are absent), ask whether files are missing instead of inferring problems from absent material.
- Write for the author in plain words ("included in the replication package", not "vendored" or "shipped"). Cite only URLs that appear in the references; never build one from a file name.

## 1. Survey (always, read-only)

Run the survey script from the package root (Python 3.8 or later, standard library only; Windows, macOS, Linux):

```
python scripts/survey.py <package root>        (Windows, if `python` is not found: py scripts\survey.py <package root>)
```

It prints a count for every mechanical check (layout, README, packages, code, hygiene, data flow, links), so none is skipped. Its matches are heuristic: confirm each in the files before reporting it. Without Python, do the same checks with your own tools, and say so in the report.

Then ask the author, in **one short message**, what you cannot infer: stage (preparing, conditionally accepted, revising after a report), journal (P&P?), repository, whether restricted data can be shared privately with the Data Editor, and **whether you may read the manuscript** (the survey lists likely manuscript files). If they cannot answer, assume "conditionally accepted, depositing at openICPSR", say so, and continue.

## 2. Check: load modules by condition

Always load `checks/readme.md` and `checks/data-provenance.md`: README problems and missing data-preparation code are what most often block acceptance. Load the others when the survey, or what you read, shows their condition:

| Condition | Load |
|---|---|
| SIVACOR artifacts (`tro/`, `stdout-*`, `.sivacorignore`) or replicator artifacts (`REPLICATION.md`, `config.do`); empty code files | `checks/folder-type.md` |
| The code uses add-on packages, libraries, or toolboxes (install steps, package folders, lock files, imports, MATLAB toolbox functions) | `checks/packages.md` |
| Compiled source code (Fortran, C, C++, CUDA), executables, or object files | `checks/compiled-code.md` |
| Program files of any kind (main file, paths, `cd`, shell-outs, cloud platforms, outputs) | `checks/code-structure.md` |
| Duplicates, hidden files, archives, large files, unread data, uncalled programs, CSV variable names that may be personal data | `checks/hygiene.md` |
| Restricted-data words; data not in the package; enclaves; `.sivacorignore` | `checks/restricted-data.md` |
| URLs or DOIs found | `checks/links.md` |
| The author lets you read the manuscript, or the data are about people | `checks/manuscript.md` |

Each module names the guidance in `references/` to load with it. `references/README.md` lists all guidance files and their source pages; the FAQ is at <https://aeadataeditor.github.io/aea-de-guidance.v3/faq.html>. Notices in the references that address website readers ("pilot project") do not limit your review.

## 3. Report

Load `checks/report.md` and follow it: a summary of at most five items; details with evidence and a fix for each; the checks run; the author's checklists for the manuscript and the deposit. In short, **"must fix"** means README and data documentation, missing code (including data-preparation code and build files), packages not declared or not installed by code, data outside trusted repositories, and anything that would stop the code from running on another computer. Most other checklist items are "recommended".

## 4. Fix, test, deposit (when the author asks)

Load `checks/fixing.md`.
