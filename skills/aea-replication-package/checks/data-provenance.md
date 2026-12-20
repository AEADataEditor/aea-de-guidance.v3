# Check: where every input comes from (always)

Missing data-preparation code is a major barrier to acceptance, and this is the check that finds it. Load with: `references/data-citations.md` for data the authors did not create; `references/code-completeness.md` when code is missing.

The survey's "Data flow" section lists (a) inputs the code reads that are neither in the package nor created by any program, and (b) inputs provided in the package that no program creates. Go through **every** entry, and confirm it in the code first: temporary files and names built at run time can be false hits. For each input:

- **Exactly as delivered by its provider** (same file, same format): the README's dataset list must name it, with source, citation, and access (and `checks/restricted-data.md` if it is not provided).
- **Made by the authors from other data** (an extract, a merge, a cleaned or collapsed file, a conversion to another format, such as `.dta` files made from data the provider distributes as SAS or CSV; files made in an enclave, on an online platform, or in other software): **the program that made it must be in the package**, even if it can run only where the confidential data are. If it is missing, that is "must fix".
- Names that suggest processing (`clean`, `final`, `analysis`, `merged`, `panel`, `sample`, ...) are flagged by the survey: ask the author when you cannot tell.
- **Confidential data read inside an enclave** (CASD, RDC, a statistical office): the files the code reads are often extracts or conversions, not the provider's files. Do not stop at "the README must describe them": **ask the author, for each file, whether it is exactly what the provider delivers**. If not, or if they cannot say, report "the program that creates these files is missing (must fix, or confirm they are delivered in this form)".
- The survey also lists **MATLAB functions** that are called but defined neither in the package nor in common MATLAB. A missing helper function is missing code ("must fix"); a toolbox function (e.g. `pca`, `skewness` from the Statistics Toolbox) must be listed in the README's requirements.
- Every function, script, or module the code calls (MATLAB functions, `source()`d R files, Python modules, Stata programs) is present or installed.

Report the result even when both lists are empty ("data provenance: checked, every input is provided or created by the code").
