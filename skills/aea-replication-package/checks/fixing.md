# Fixing, testing, depositing (when the author asks)

Change files only after the author agrees, in small, reviewable edits. Typical fixes, each described in the guidance:

- README sections following the [template README](https://social-science-data-editors.github.io/template_README/) (`references/template-readme.md`); a README that matches the files, the programs, and the manuscript.
- A main file that runs everything, with a single root directory setting (`references/main-file.md`); absolute paths replaced by paths relative to that root (`references/paths.md`).
- A setup program that installs every package into the project: Stata `ado/` folder, R `renv`, Python `venv`/`conda` with requirements, Julia `Project.toml` (`references/dependencies.md`).
- A `Makefile` or build script for compiled code (`references/code-completeness.md`).
- Displays written to an empty (or created-on-the-fly) output folder, the authors' versions kept in a separate folder such as `results_reference` (`references/displays.md`).
- Data citations in the README's references and the manuscript, and data availability statements (`references/data-citations.md`).

After fixing, suggest testing (`references/testing.md`).

**Depositing**: when the package is ready, walk the author through the deposit from `references/deposit-openicpsr.md` (default) or `references/deposit-other-repositories.md`, as a checklist they complete themselves (title "Data and Code for: *title of paper*", metadata, no ZIP uploads, no restricted data). Remind them that the [Data and Code Availability Form](https://www.aeaweb.org/journals/forms/data-code-availability) is submitted with the manuscript files. P&P papers: `references/pandp.md`. After a replication report: `references/after-submission.md`.
