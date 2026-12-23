# Check: data that are not in the package

Load with: `references/restricted-data.md` (README requirements for data that cannot be provided, sharing privately with the Data Editor) and `references/package-structure.md`; `references/separate-deposits.md` for data in other deposits (DOIs the replicator downloads, ICPSR restricted, PSID, DataLumos, data with their own license).

Signals: anything the README or code calls restricted, confidential, proprietary, licensed, "not included", "available on request", or that sits on a server or in an enclave; files in `.sivacorignore`; well-known restricted sources (RDC/FSRDC, national statistical offices' registers, IPUMS restricted, PSID restricted, Compustat, CRSP, WRDS, Bloomberg, Orbis, administrative data).

The README must still let a replicator get the data and run the code:

- access: who, how, cost, time, minimum access period, restrictions, project identifier;
- how long the data are preserved in the restricted-access location;
- an affirmation of support for replication checks (AEA policy: preserve data and code at least five years, provide reasonable assistance);
- a codebook;
- which results can be reproduced without the data, and from which (intermediate) files.

The programs that processed the data are required even if they ran inside an enclave (`checks/data-provenance.md`). Data the replicator downloads must come from a trusted repository or the provider's archive, not a personal website, Dropbox, Google Drive, GitHub without an archived release, or a computing platform. When code can run only in an enclave, checklist steps 2-4 rank "recommended" (unless the Data Editor asked for them), step 5 is not possible, and the author says so when submitting.
