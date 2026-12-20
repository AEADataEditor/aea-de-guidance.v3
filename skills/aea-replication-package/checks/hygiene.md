# Check: clutter, duplicates, obsolete files, personal data

Load with: `references/package-structure.md` (layout, 1,000-file limit, ZIP files, `__MACOSX`); `references/licensing.md` if the LICENSE file is missing, differs from what the README says, or the package redistributes data the authors did not create.

- **Size and count**: more than 1,000 files; files over 100 MB or 2 GB; zero-byte or tiny files (likely placeholders: "cannot tell", ask).
- **Clutter**: duplicates (same content), `__MACOSX`, `.DS_Store`, `.Rhistory`, editor backups, large logs, ZIP or other archives, hidden files and tool folders (`.github/`, AI-assistant instruction files).
- **Probably obsolete files**: programs that no other program calls and the README does not mention, data files no program reads (both in the survey's "Data flow" section), copies of input files in code folders, old versions (`_old`, `copy`, `v2`). They are a nuisance, not a barrier: ask the author, and report them as "recommended: delete before depositing, or document in the README". An uncalled program that creates an input file is not obsolete: the README or the main file must run it.
- **Possible personal information (PII)** in data the authors will publish: check only variable names (the CSV header lines the survey prints; variable lists in codebooks or code) for names, addresses, birth dates, IDs, phone numbers, e-mails, exact coordinates. Never read data rows. If the data are not present, report "cannot tell", not "none found".
- A missing license is "recommended".
