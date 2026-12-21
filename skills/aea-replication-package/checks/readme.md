# Check: the README (always)

Load with: `references/readme.md` (requirements) and `references/code-checklist.md` (the AEA checklist). Load `references/template-readme.md` (the template README, with instructions and examples per section) when you check README content in detail or draft README text.

Read the README in full. PDF or DOCX: `pdftotext -layout`, `pandoc -t plain`, or `unzip -p file.docx word/document.xml`. Text extracted from PDFs can garble file names: do not report a name mismatch on that evidence alone.

## Sections

- Present at the root? Which required sections are present: data availability and provenance (with a statement about rights in two parts: right to use, and right to publish the data provided), dataset list, computational requirements (software and versions, packages, controlled randomness, memory, storage, runtime), description of programs, instructions to replicators, list of tables and programs, references.
- A section that is present but thin counts as missing: runtime without hardware, "any modern Stata", a dataset list without file names.
- Do the instructions claim more than the package can do ("run main to reproduce all results" when some data are not provided)? Are expected numerical discrepancies documented?

## One README

The README alone holds every required element, in PDF, TXT, or Markdown (DOCX, RTF, or LaTeX only as an additional source of the same text). The survey flags several README files near the root, and other documents whose names suggest README content (a data availability statement, replication instructions, data access).

- Another README is acceptable only as an identical copy in another format, or as a subfolder README that adds detail.
- Additional documents are acceptable only for detail beyond what the README needs, or too long to include (a multi-page access procedure, a codebook). The README must then **summarize** what matters (for access: an application is needed, to whom, approximate cost and time) and name the document.
- Read flagged documents before judging: the signed AEA Data and Code Availability Form is a submission form, not README content.
- A README that delegates required content ("see the data availability statement") is "must fix": merge the content, or summarize it and keep the document as detail (`references/readme.md`, section on additional documents).

## Cross-checks (these find the most concrete problems)

- Files and folders the README lists (dataset list, "provided: yes", LICENSE, documentation) against the files present, and the reverse.
- Data files the code reads (`use`, `import`, `read_csv`, `readRDS`, `load`, `pd.read_*`, `xlsread`, ...) against the README's dataset list.
- Programs the README's list of tables and programs names against the program files present and the calls in the main file.
- Every package the code uses against the README's software requirements (details in `checks/packages.md`).
