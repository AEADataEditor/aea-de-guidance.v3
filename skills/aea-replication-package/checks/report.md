# Writing the report

Start with a **summary of at most five items**: the changes that matter most for acceptance, in the order of severity below. Then the details, in this order: README (with the cross-checks); data citations and availability; restricted data; code completeness and data provenance; checklist steps 1 (main file), 2 (paths), 3 (dependencies), 4 (displays), 5 (testing); hygiene; license; deposit.

For each item: **status** (OK / needs work / cannot tell), **evidence** (`file:line`, or what is missing), **fix**, and the guidance URL (from the `Source:` lines and links in `references/`; never built from a file name). Put "must fix before submission" before "recommended".

**Severity**, as in the Data Editor's reports:

- "Must fix": README and data documentation (data availability, access, preservation, citations, codebooks; required content left to another document); missing code, including data-preparation code and build files for compiled code; packages used but not declared in the README or not installed by a program that names their source (also when copies are included); compiled, platform-specific files in the package (Stata plugins excepted); data outside trusted repositories; anything that stops the code from running on another computer (an absolute path to the author's drive, a package that is never installed).
- "Recommended": other checklist items (main file, paths, displays), obsolete files, a missing license; checklist steps 2-4 when code runs only in an enclave or a SIVACOR run certified it.
- Do not rank speculation: with indirect evidence (garbled PDF text, absent data), say "cannot tell". Keep "must fix" short: a long list hides what blocks acceptance.

Add a short **checks run** list: each survey section and each check module, with its result in a few words ("data provenance: 3 inputs without source or code", "links: not checked, author declined"), so that a check not done is visible. End with what you could not verify (code not run, data or manuscript not available, restricted data not inspected, openICPSR metadata not seen).

**End with two checklists for the author**, for what you cannot see (manuscript items you checked with permission become findings instead):

- *Manuscript*: all data cited in the reference list; the replication package cited in the text; if data on people, ethics/IRB approval (board, home institution, protocol number) or exemption in the title-page footnote; changes since conditional acceptance described in a response letter.
- *Deposit (openICPSR)*: title "Data and Code for: *title of paper*"; authors and affiliations in the same order as the manuscript; no ZIP files visible; README in PDF, TXT, or Markdown; metadata fields marked "suggested" filled in; no restricted data or unauthorized personal data uploaded.
