# Check: how the code runs (checklist steps 1, 2, 4)

Load the guidance for what needs work: `references/main-file.md` (one main file), `references/paths.md` (paths; its `sed` fix for backslashes must not touch LaTeX strings), `references/displays.md` (outputs), `references/code-completeness.md` (missing steps, manual steps, cloud platforms), `references/testing.md` (testing, SIVACOR, Docker).

- **Software**: `.do`/`.ado` (Stata), `.R`/`.Rmd` (R), `.py`/`.ipynb` (Python), `.m`/`.mod` (MATLAB, Dynare), `.jl` (Julia), `.sas`, compiled code (`checks/compiled-code.md`), GUI tools (ArcGIS, Excel), shell or cluster scripts (`.sh`, SLURM `sbatch`), or several of these.
- **Main file**: one script that runs everything (`main.do`, `master.do`, `main.R`, `run_all.*`), or several scripts, possibly in several languages, in an order only the README explains? Does a Stata main file shell out to R or Python (`shell`, `!`), and would it notice a failure?
- **Paths**: drive letters and home directories; backslashes in file paths (not in LaTeX strings such as `\\midrule`, or `\\` in `esttab`/`file write` lines); `cd`/`setwd()` not derived from one root (including chains like `setwd("../../Data")`); file names that differ only in case.
- **Outputs**: tables and figures written to files (`graph export`, `esttab`, `ggsave`, `savefig`, ...)? An output folder already holding the authors' results (except in SIVACOR output)? Tables assembled or edited by hand (Excel workbooks, hand-edited `.tex`)?
- **Manual steps**: downloads, unzipping, numbers typed in by hand, GUI steps: missing code ("must fix" if results depend on them).
- **Cloud platforms and web services** (Google Earth Engine, cloud notebooks, APIs, survey platforms): listed as requirements? All code run there included? Their outputs deposited? A platform is not a trusted archive.

Severity: steps 1, 2, and 4 are "must fix" only if they would stop the code from running on another computer (an absolute path to the author's drive) or the Data Editor asked for them; otherwise "recommended". When code can run only inside an enclave or on a secure server, they rank "recommended".
