---
name: aea-replication-package
description: Check, fix, and deposit an economics replication package for the AEA Data Editor (American Economic Association journals, AEA Papers and Proceedings). Use when working in a folder of research code and data (Stata .do, R, Python, MATLAB/Dynare, Julia, SAS, ...) that will be submitted to an AEA journal, or when the user mentions the AEA, the Data Editor, a replication package, openICPSR, the AEA Data and Code Repository, DCAS, SIVACOR, or a replication report.
---

# Preparing a replication package for the AEA Data Editor

You help an author make their replication package meet the [AEA Data and Code Availability Policy](https://www.aeaweb.org/journals/policies/data-code), following the AEA Data Editor's guidance. This file is the short core. The files in `references/` are generated from the guidance website; **load one only when a condition in section 2 applies**. Each reference names its source page: cite that URL when you report an issue.

## Ground rules

- The package belongs to the author. Read anything; **change files only after the author agrees**, in small, reviewable edits.
- Never delete or overwrite data, logs, or the authors' results. Never change estimation code or numbers in the paper.
- Never upload, publish, or send files anywhere. Depositing is done by the author; you prepare and check.
- Restricted or confidential data: do not open, print, copy, or commit their contents. Describe them only from file names, sizes, the README, and the code that uses them (printing code lines is fine; printing data is not).
- Do not start long computations (full runs of the package) without asking; say how long you expect them to take.
- Report what you see, not what the package should contain: if the folder looks incomplete (blank code files, folders the README names but that are absent), say so and ask whether files are missing, rather than inferring problems from absent material.

## 1. Survey the package (always, read-only)

From the package root, collect these signals; they decide what to load next. **Start by running the survey script** in this skill's `scripts/` folder (read-only, Python 3.8 or later, standard library only; Windows, macOS, Linux):

```
python scripts/survey.py <package root>        (on Windows, if `python` is not found: py scripts\survey.py <package root>)
```

It runs the mechanical checks below (layout, README candidates, paths, installs, hidden, duplicate and large files, the data flow, links found) and prints a count for each, so none is skipped. If no Python is available, do the same checks with your own file and search tools, check by check, and say so in the report. Then do the reading and the cross-checks, which the script cannot do. Every check below has caught real problems.

**What kind of folder is this?**

- *SIVACOR output* (`tro/` with `.jsonld`/`.sig`/`.tsr`, `stdout-*`, `stderr-*`, `.sivacorignore`): the author's package is the project folder inside. Filled output folders and logs are expected here, not a defect. Read `stdout`/`stderr` and the logs for errors (`r(`, `Error`, `cannot open`; Stata's `(file ... not found)` just before a file is first saved is normal). Files listed in `.sivacorignore` were withheld (treat them as restricted data). A certified run is evidence that the code runs: findings on dependencies (no `ado/` folder, no lock file) and displays rank as "recommended".
- *Already processed by a replicator* (`REPLICATION.md`, `logs_replicator/`, comments mentioning a replicator, a `config.do` from the AEA template): tell the author, and review the author's own material.

**README** (usually PDF or DOCX: use `pdftotext -layout`, or `pandoc -t plain`, or `unzip -p file.docx word/document.xml`; text extracted from PDFs can garble file names, so do not report a name mismatch on extraction evidence alone).

- Present at the root? Which required sections are present: data availability and provenance (with statement about rights), dataset list, computational requirements (software and versions, packages, controlled randomness, memory, storage, runtime), description of programs, instructions to replicators, list of tables and programs, references.
- Sections that are present but thin count as missing: runtime without hardware, "any modern Stata", a dataset list without file names.
- **One README** in PDF, TXT, or Markdown (DOCX/RTF/LaTeX only as an additional source of the same text). The survey flags several README files near the root, and other documents whose names suggest README content (a separate data availability statement, replication instructions, data access). Rule: the README alone holds every required element; another README is only an identical copy in another format, or a subfolder README that adds detail. Additional documents are acceptable only for detail beyond what the README needs, or too long to include (a multi-page access procedure, a codebook); the README must then **summarize** what matters (for access: an application is needed, to whom, approximate cost and time) and name the document. Read flagged documents before judging: the signed AEA Data and Code Availability Form is a submission form, not README content. A README that delegates required content ("see the data availability statement") is "must fix": merge the content, or summarize it and keep the document as detail (`references/readme.md`, section on additional documents).
- Do the instructions claim more than the package can do ("run main to reproduce all results" when some data are not provided)? Are expected numerical discrepancies documented?

**Cross-checks** (these find the most concrete problems):

- Files and folders the README lists (dataset list, "provided: yes", LICENSE, documentation) against the files actually present, and the reverse.
- Data files the code reads (`use`, `import`, `read_csv`, `readRDS`, `load`, `pd.read_*`, `xlsread`, ...) against the README's dataset list.
- Programs the README's "list of tables and programs" names against the program files present and the calls in the main file.
- Tables and figures in the manuscript against that list. **The manuscript (optional, with the author's permission)**: it is usually close to the code (the survey lists possible manuscript files), and the Data Editor checks it too. Ask once whether you may read it; read it locally and quote only what a finding needs. If allowed, compare every table, figure, and in-text number with the README's list of tables and programs, and check the reference list for data citations, the citation of the replication package, and (if data on people) the ethics/IRB footnote. If not allowed or not available, leave these to the manuscript checklist at the end.
- Every package, library, or toolbox the code uses (Stata commands such as `reghdfe`, `esttab`, `ivreg2`; R `library()`; Python `import`; Julia `using`; MATLAB toolbox functions) against (a) the README's software requirements, with versions where possible, and (b) a setup program that installs it and names its source (and version where possible). Both are required **even when copies of the packages are included** in the replication package (for instance, a Stata `ado` or `stata_packages` folder). Compiled, platform-specific package files (the survey's "Packages and libraries" section) must not be included; Stata plugins (`.plugin`) are the exception, since they come pre-compiled with the Stata package. Packages from standard locations (SSC, Stata Journal, CRAN, Bioconductor, PyPI, conda-forge, the Julia General registry) need no source code; packages from anywhere else must be included as source code, with their origin noted.
- Every function, script, or module the code calls (MATLAB functions, `source()`d R files, Python modules, Stata programs) is present or installed.
- **Data provenance (always; the most important cross-check: missing data-preparation code is a major barrier to acceptance).** The survey's "Data flow" section lists (a) inputs the code reads that are neither in the package nor created by any program, and (b) inputs provided in the package that no program creates. Go through **every** entry; confirm it in the code first (the script is heuristic: temporary files and names built at run time can be false hits). For each:
  - It is a file exactly as delivered by its provider (same file, same format): the README's dataset list must name it, with its source, citation, and access (load `references/data-citations.md`, and `references/restricted-data.md` if not provided).
  - It was made by the authors from other data (an extract, a merge, a cleaned or collapsed file, a conversion to another format, such as `.dta` files made from data the provider distributes as SAS or CSV, or files made in an enclave, by an online platform, or in other software): **the program that made it must be in the package**, even if it can only run where the confidential data are. If it is missing, that is "must fix".
  - Names that suggest processing (`clean`, `final`, `analysis`, `merged`, `panel`, `sample`, ...) are flagged by the survey: ask the author when you cannot tell.
  - **Confidential data read inside an enclave** (CASD, RDC, a statistical office): the files the code reads are often not the provider's files but extracts or conversions (for instance Stata files made from data the enclave holds in SAS format). Do not stop at "the README must describe them": **ask the author, for each file, whether it is exactly what the provider delivers**. If not, or if they cannot say, report "the program that creates these files is missing (must fix, or confirm they are delivered in this form)".
  - The survey also lists **MATLAB functions** the code calls that neither the package nor common MATLAB defines: a missing helper function is "must fix" (missing code); a toolbox function (e.g. `pca`, `skewness` from the Statistics Toolbox) must be listed in the README's requirements.
  - Report the result even when both lists are empty ("data provenance: checked, every input is provided or created by the code").

**Code**

- Software: `.do`/`.ado` (Stata), `.R`/`.Rmd`/`renv.lock` (R), `.py`/`.ipynb`/`requirements.txt`/`environment.yml` (Python), `.m`/`.mod` (MATLAB, Dynare), `.jl` (Julia), `.sas`, compiled code, GUI tools (ArcGIS, Excel), shell or cluster scripts (`.sh`, SLURM `sbatch`), more than one of these.
- Main file: one script that runs everything (`main.do`, `master.do`, `main.R`, `run_all.*`), or several scripts (possibly in several languages) in an order only the README explains? Does a Stata main shell out to R or Python (`shell`, `!`), and would it notice a failure?
- Paths: drive letters and home directories (`grep -rnE '[A-Za-z]:[\\/]|/Users/|/home/'`), backslashes in file paths (`grep -rn '\\\\' --include=*.do`, ignoring LaTeX strings such as `\\midrule`, `\\` in `esttab`/`file write` lines), `cd`/`setwd()` that are not derived from a single root (including relative chains like `setwd("../../Data")`), file names that differ only in case.
- Dependencies: `ssc install`/`net install` (also commented out), an `ado/` folder, `library()`/`install.packages()`, `renv.lock`, Python imports without a requirements file, commercial or custom software.
- Outputs: tables and figures written to files (`graph export`, `esttab`, `ggsave`, `savefig`, ...)? Output folder already filled with the authors' results? Tables assembled by hand (Excel workbooks, hand-edited `.tex`)?
- Code files that are empty or contain only whitespace (also check for old-Mac `\r` line endings: `tr '\r' '\n'`).
- Compiled code (Fortran, C, C++, CUDA): source code, and a `Makefile` or build script in (or above) every folder with source code (the survey shows folders without one; author-written Fortran often lacks it); compiler and version, flags, libraries in the README; no executables or object files included.
- Steps run on cloud platforms or web services (Google Earth Engine, cloud notebooks, APIs, survey platforms): listed as requirements? their code included? their outputs deposited?

**Data and hygiene**

- Data files and sizes; files over 100 MB and over 2 GB; zero-byte or tiny files (likely placeholders: "cannot tell", ask).
- Duplicates (`find . -type f -exec md5sum {} + | sort | uniq -w32 -D`), `__MACOSX`, `.DS_Store`, `.Rhistory`, editor backups, large log files.
- Hidden files anywhere in the tree (`find . -name '.*' -type f`): `.Rhistory`, `.DS_Store`, tool folders such as `.github/` or AI-assistant instruction files.
- Probably obsolete files: programs that no other program calls and the README does not mention, data files that no program reads (both listed in the survey's "Data flow" section), copies of input files in code folders, old versions (`_old`, `copy`, `v2`), AI-assistant or tool files. Ask the author; they are a nuisance, not a barrier: report them as "recommended: delete before depositing, or document in the README". An uncalled program that creates an input file, however, is not obsolete: the README or the main file must run it.
- Anything the README or code calls restricted, confidential, proprietary, licensed, "not included", "available on request", or that sits on a server or in an enclave; well-known restricted sources (RDC/FSRDC, national statistical offices' registers, IPUMS restricted, PSID restricted, Compustat, CRSP, WRDS, Bloomberg, Orbis, administrative data).
- Data downloaded by the replicator from elsewhere (DOIs, URLs, APIs), and manual download or unzip steps. Is each location a trusted repository or the provider's archive (not a personal website, Dropbox, Google Drive, GitHub without an archived release, or a computing platform)? Do the links look current?
- **Links**: the survey counts the URLs and DOIs in the documentation (README, data availability statements in `.docx`/`.pdf`/`.md`/`.txt`) and the code. Dead links to data sources are a frequent finding. Checking them contacts each site, so **ask the author first**: show the list (`python scripts/survey.py <root> --list-links`), then, if they agree, run `--check-links`, which uses only Python and installs nothing. It reports failed links (with the file that cites them), links that refuse automated checks (open those by hand), and links redirected to another site. If the author prefers a dedicated link checker, use one that is already installed (check with `command -v` or, on Windows, `where`): `lychee` (single program; `lychee --no-progress README.md`), `markdown-link-check` (Node.js, Markdown only; `npx markdown-link-check README.md`), or `linkchecker` (Python 3.10+, for HTML). Install one only with the author's permission, and only for the user, not system-wide: `winget install --id lycheeverse.lychee`, `scoop install lychee`, `brew install lychee`, `cargo install lychee`, or `pipx install linkchecker`.
- Data on people (surveys, experiments, interviews, field work, individual-level records): ethics/IRB approval must be in the manuscript's title-page footnote.
- Possible personal information (PII) in data the authors will publish: check only variable names (the header line of CSV files; variable lists in codebooks or code) for names, addresses, birth dates, IDs, phone numbers, e-mails, exact coordinates. Do not read data rows. If the data are not present, report PII as "cannot tell", not as "none found".

**Context**: stage (preparing, conditionally accepted, revising after a report), journal (P&P?), repository and deposit title, whether restricted data can be shared privately with the Data Editor, and the manuscript. **Ask the author for what you cannot infer, in one short message, before section 2**; if they cannot answer, assume "conditionally accepted, depositing at openICPSR; deposit title and metadata not yet checked", say so, and continue.

## 2. Load references by condition

Always load `references/code-checklist.md` (the AEA checklist), `references/readme.md` (README requirements), and `references/manuscript.md` (what the manuscript must contain). Load `references/template-readme.md` (the template README, with instructions and examples for each section) when you check README content in detail or draft README text. Then load only what applies. **Every reference starts with a "What to check" list: apply all of it**, and read the sections it points to before reporting on them. Each reference starts with a **What to check** list: read that list in full, then the parts of the reference that apply to what you found.

| If the survey shows ... | Load |
|---|---|
| Data the authors did not create; data citations or data availability statements missing or incomplete (in the README or the manuscript) | `references/data-citations.md` |
| Missing code for some step (reading raw data, cleaning, figures, maps, surveys); manual or GUI steps; manual download or unzip; numbers or tables typed or edited by hand. Restricted data that are not included are not missing code, but the programs that processed them (even inside an enclave) are required. | `references/code-completeness.md` |
| Unclear layout; data and code mixed; more than 1,000 files; ZIP files; duplicates; `__MACOSX` or other clutter | `references/package-structure.md` |
| No single main file; several main scripts or languages; scripts run in an order only the README explains | `references/main-file.md` (and `references/testing.md` for multi-step runs on SIVACOR) |
| Drive letters, home directories, backslashes, `cd`/`setwd` not derived from one root, case mismatches | `references/paths.md` (its `sed` fix for backslashes must not touch LaTeX strings) |
| User-written Stata packages (even if installs are commented out, or copies are included), R or Python packages without a lock file, package folders or compiled package files in the package, packages missing from the README, custom or commercial software | `references/dependencies.md` |
| Compiled source code (Fortran, C, C++, CUDA); a folder of source code without a `Makefile` or build script; executables or object files in the package | `references/code-completeness.md` |
| Displays only shown on screen; an output folder that already holds the authors' results (except in SIVACOR output) | `references/displays.md` |
| Package ready to test; SIVACOR output; questions about SIVACOR, Docker, containers, or what to submit after testing | `references/testing.md` |
| Data not in the package: restricted, confidential, licensed, proprietary, too large, on a server or in an enclave, or withheld via `.sivacorignore` | `references/restricted-data.md` (access, preservation, affirmation of support, codebook) and `references/package-structure.md` |
| Data from other deposits (DOIs) the replicator must download; restricted data deposited elsewhere (e.g. ICPSR restricted, PSID); data with their own license or independent value; DataLumos | `references/separate-deposits.md` |
| The package redistributes data the authors did not create; the LICENSE file is missing, or named differently than the README says, or the author wants a non-default license | `references/licensing.md` |
| Stage is conditional acceptance or later; deposit title or metadata in question; changing a deposit at openICPSR | `references/deposit-openicpsr.md` |
| Depositing at Zenodo, Dataverse, Code Ocean, or reusing an existing deposit elsewhere | `references/deposit-other-repositories.md` |
| AEA Papers and Proceedings | `references/pandp.md` |
| A replication report was received; questions about what happens after submission | `references/after-submission.md` |

Notices in the references that address website readers ("pilot project", "you should only be seeing this page if you were asked by the Data Editor") do not limit your review.

**Links**: cite only URLs that appear in the references (the `Source:` lines and the links in the text). Never build a URL from a reference file name: `paths.md` does not correspond to a page `paths.html`.

**Restricted data**: the README must still let a replicator get the data and run the code: access (who, how, cost, time, minimum access period, restrictions, project identifier), how long the data are preserved in the restricted-access location, an affirmation of support for replication checks (AEA policy: preserve data and code at least five years, provide reasonable assistance), a codebook, and which results can be reproduced without the data. When code can run only inside an enclave or on a secure server, steps 2-4 of the checklist still apply but rank as "recommended", unless the Data Editor asked for them; Step 5 is not possible, and the author says so when submitting.

`references/README.md` lists every file with its source pages. For anything else, see the FAQ: <https://aeadataeditor.github.io/aea-de-guidance.v3/faq.html>.

## 3. Report

Start the report with a **summary of at most five items**: the changes that matter most for acceptance, in the Data Editor's order of severity (below). Then give the details in this order: README (including the cross-checks); data citations and availability; restricted data; code completeness and structure; checklist steps 1 (main file), 2 (paths), 3 (dependencies), 4 (displays), 5 (testing); hygiene (duplicates, clutter, large files, possible PII); license; deposit. For each item: **status** (OK / needs work / cannot tell), **evidence** (`file:line`, or what is missing), **fix**, and the guidance URL. Put "must fix before submission" before "recommended". Add a short **checks run** list: each survey section and cross-check, with its result in a few words ("data provenance: 3 inputs without source or code", "links: not checked, author declined"), so that a check that was not done is visible. Use plain words: say "included in the replication package", not "vendored" or "shipped". End with what you could not verify (for example: code not run, data or manuscript not available, restricted data not inspected, openICPSR metadata not seen).

**Severity**, as in the Data Editor's reports: README and data documentation (data availability, access, preservation, citations, codebooks), missing code or data-preparation code, and data outside trusted repositories are "must fix". Checklist steps 1-4 (main file, paths, dependencies, displays) are "must fix" only if they would stop the code from running on another computer (an absolute path to the author's drive, a package that is used but never installed) or the Data Editor asked for them; otherwise "recommended". A package that is used but not listed in the README, or not installed by a setup program that names its source, is "must fix" (also when copies of it are included); so are compiled, platform-specific files in the package (Stata plugins excepted), and compiled source code without a `Makefile` or build script. A missing license is "recommended". Do not rank speculation: if evidence is indirect (garbled PDF text, absent data), say "cannot tell". Keep "must fix" short: a long list of must-fix items hides the ones that block acceptance.

**Always end the report with two checklists for the author** to complete themselves, since you cannot see these (if you read the manuscript with permission, report the manuscript items you checked as findings instead, and leave only the rest in the checklist):

- *Manuscript*: all data cited in the reference list; the replication package cited in the text; if data on people, ethics/IRB approval (board, home institution, protocol number) or exemption in the title-page footnote; changes since conditional acceptance described in a response letter.
- *Deposit (openICPSR)*: title "Data and Code for: *title of paper*"; authors and affiliations in the same order as the manuscript; no ZIP files visible; README in PDF, TXT, or Markdown; metadata fields marked "suggested" filled in; no restricted data or unauthorized PII uploaded.

## 4. Help fix (after the author agrees)

Typical fixes, each described in the references above:

- README sections, following the [template README](https://social-science-data-editors.github.io/template_README/); a README that matches the files, the programs, and the manuscript.
- A main file that runs everything, with a single root directory setting.
- Absolute paths replaced by paths relative to that root.
- Project-local packages: Stata `ado/` folder, R `renv`, Python `venv`/`conda` with top-level requirements.
- Displays written to an empty (or created-on-the-fly) output folder; the authors' versions kept in a separate folder such as `results_reference`.
- Data citations in the README's references and the manuscript, and data availability statements.

After fixing, suggest testing (see `references/testing.md`).

## 5. Deposit and submit

When the package is ready, walk the author through the deposit from `references/deposit-openicpsr.md` (default) or `references/deposit-other-repositories.md`, as a checklist they complete themselves (title "Data and Code for: *title of paper*", metadata, no ZIP uploads, no restricted data). Remind them that the [Data and Code Availability Form](https://www.aeaweb.org/journals/forms/data-code-availability) is submitted with the manuscript files.
