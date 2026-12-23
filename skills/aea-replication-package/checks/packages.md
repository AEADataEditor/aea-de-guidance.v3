# Check: packages, libraries, toolboxes

Load with: `references/dependencies.md` (checklist step 3: the rules, and how to install packages into the project for Stata, R, Python, Julia, MATLAB).

For every add-on the code uses (Stata commands such as `reghdfe`, `esttab`, `ivreg2`; R `library()`; Python `import`; Julia `using`; MATLAB toolbox functions; commercial or custom software):

1. **Declared**: listed in the README's software requirements, with the version where possible.
2. **Installed by a program**: a setup program (or a section of the main program) installs it and names its source, and the version where possible (`ssc install`, `net install ... from()`, `renv.lock`, `requirements.txt`/`environment.yml`, `Project.toml`/`Manifest.toml`; install lines that are commented out do not count). This is required **even when copies of the packages are included** in the replication package (for instance, a Stata `ado` or `stata_packages` folder): the program documents where they came from.
3. **No compiled, platform-specific files of packages** (`.dll`, `.so`, `.dylib`, MATLAB `.mex*`, `renv/library`, virtual environments, `site-packages`): they work on one platform only and push the package toward the 1,000-file limit. Exception: Stata plugins (`.plugin`) come pre-compiled with the Stata package and may stay in an included `ado` folder.
4. **Source code only where needed**: packages from standard locations (SSC, Stata Journal, CRAN, Bioconductor, PyPI, conda-forge, the Julia General registry) need none; packages from anywhere else (personal websites, files from colleagues, modified code) are included as source code, with their origin noted.

The survey's "Packages and libraries" section counts package folders and compiled files; its "install steps" and "lock / environment files" lists show what is installed. Compare them with what the code calls. MATLAB toolboxes cannot be installed by code: they belong in the README's requirements, with versions (`ver`).

Severity: a package used but not declared, or not installed by a program that names its source, is "must fix" (also when copies are included), and so are compiled package files (Stata plugins excepted). A package folder without those problems is fine.
