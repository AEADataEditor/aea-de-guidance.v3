#!/usr/bin/env python3
"""Read-only survey of a replication package, for the aea-replication-package skill.

Usage:
    python survey.py [PACKAGE_ROOT]                 mechanical checks, no network
    python survey.py [PACKAGE_ROOT] --list-links    also list the URLs found (no network)
    python survey.py [PACKAGE_ROOT] --check-links   also check that each URL responds (network)

Runs on Windows, macOS and Linux with Python 3.8 or later, standard library only.
Changes nothing. Data files are not opened, except the first line of CSV files
(variable names only, to flag possible personal data).
--check-links sends one request to each URL found in the README and the code;
ask the author before using it.
"""
import argparse
import hashlib
import os
import re
import sys
import zipfile
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True  # keep the skill folder clean
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dataflow  # noqa: E402

N = 15  # hits shown per check
CODE_EXT = {".do", ".ado", ".r", ".rmd", ".qmd", ".py", ".ipynb", ".m", ".jl", ".sas", ".sh",
            ".bat", ".ps1", ".f90", ".f", ".c", ".cpp", ".h", ".gms", ".mod", ".sps", ".js"}
TEXT_EXT = {".md", ".txt", ".tex", ".html", ".htm", ".rst"}
DATA_EXT = {".dta", ".csv", ".rds", ".rda", ".rdata", ".parquet", ".xlsx", ".xls", ".sav",
            ".sas7bdat", ".mat", ".shp", ".tif", ".tiff", ".json", ".feather", ".gpkg", ".nc"}
ARCHIVE_EXT = {".zip", ".7z", ".tar", ".gz", ".tgz", ".rar", ".bz2", ".xz"}
LOG_EXT = {".log", ".smcl", ".rout"}
DEP_DIRS = re.compile(r"(^|/)(ado|plus|personal|stata_packages|site-packages|renv|venv|node_modules)(/|$)", re.I)
SKIP_DIRS = {".git", ".svn", ".hg"}
# compiled, platform-specific files (shared libraries, MATLAB mex, Python extensions, executables); Stata .plugin files are allowed
BINARY_RX = re.compile(r"\.(dll|so(\.\d+)*|dylib|mex\w*|pyd|o|a|lib|jnilib|exe)$", re.I)
MANUSCRIPT_RX = re.compile(r"(paper|manuscript|draft|article|submission|revision|accepted|main|appendix|online.?appendix)", re.I)

RX = {
    "drive": re.compile(r"(^|[^A-Za-z0-9])[A-Za-z]:(\\|/[^/])|/Users/|/home/|[\"' ]~/"),
    "backslash": re.compile(r"\"[^\"]*\\[A-Za-z0-9_.$]"),
    "latex": re.compile(r"\\(midrule|toprule|bottomrule|hline|cline|multicolumn|textbf|textit|emph|begin|end|item|cr|tabularnewline|_|%|\\)"),
    "cd": re.compile(r"^\s*(cd\s|setwd\(|os\.chdir|cd\()", re.M),
    "install": re.compile(r"(ssc install|net install|install\.packages|remotes::install|devtools::install|pip install|conda install|Pkg\.add)"),
    "shell": re.compile(r"^\s*(shell\s|!|winexec\s|system\()", re.M),
    "cloud": re.compile(r"(ee\.Initialize|earthengine|googleapis|boto3|bigquery|api_key|apikey|requests\.get|httr::GET|download\.file|copy\s+\"?https?:|wget\s|curl\s)", re.I),
    "restricted": re.compile(r"(confidential|restricted|proprietary|not included|not provided|available (up)?on request|data use agreement|\bDUA\b|enclave|secure server|\bF?RDC\b)", re.I),
    "pii": re.compile(r"(name|address|street|birth|\bdob\b|ssn|social.?sec|e-?mail|phone|\bzip\b|latitude|longitude|ip_?addr)", re.I),
    "url": re.compile(r"(https?://[^\s<>\"'`)\]}|\\]+|\bdoi:\s*10\.\d{4,9}/[^\s<>\"'`)\]}]+)", re.I),
}


def out(s=""):
    print(s)


def section(t):
    out(f"\n=== {t} ===")


def hits(label, lines):
    lines = list(lines)
    out(f"--- {label}: {len(lines)}")
    for ln in lines[:N]:
        out(f"    {ln}")
    if len(lines) > N:
        out(f"    ... {len(lines) - N} more")


def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            yield Path(dirpath) / f


def rel(p, root):
    return p.relative_to(root).as_posix()


def read_text(p, limit=20_000_000):
    try:
        if p.stat().st_size > limit:
            return ""
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def is_executable(p):
    """Compiled program (ELF, Windows, Mach-O), recognised by its first bytes."""
    try:
        with open(p, "rb") as fh:
            head = fh.read(4)
    except OSError:
        return False
    return head == b"\x7fELF" or head[:2] == b"MZ" or head in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe")


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.0f} PB"


def text_of_docx(p):
    try:
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
            rels = z.read("word/_rels/document.xml.rels").decode("utf-8", "ignore") \
                if "word/_rels/document.xml.rels" in z.namelist() else ""
        return re.sub(r"<[^>]+>", " ", xml) + "\n" + " ".join(re.findall(r'Target="(https?://[^"]+)"', rels))
    except (OSError, KeyError, zipfile.BadZipFile):
        return ""


def text_of_pdf(p):
    """Link targets and visible URLs from a PDF, without external tools. May be incomplete."""
    try:
        raw = p.read_bytes()
    except OSError:
        return ""
    parts = [m.decode("latin-1") for m in re.findall(rb"/URI\s*\(([^)]*)\)", raw)]
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        try:
            parts.append(zlib.decompress(m.group(1)).decode("latin-1", "ignore"))
        except zlib.error:
            pass
    return "\n".join(parts)


def clean_url(u):
    u = u.strip().rstrip(".,;:!?*_'\"")
    if u.lower().startswith("doi:"):
        u = "https://doi.org/" + u[4:].strip()
    while u.endswith(")") and u.count("(") < u.count(")"):
        u = u[:-1]
    return u


def check_url(u, timeout=20):
    import urllib.request
    import urllib.error
    headers = {"User-Agent": "Mozilla/5.0 (compatible; replication-package-link-check)"}
    last = None
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(u, method=method, headers=dict(headers, **({"Range": "bytes=0-0"} if method == "GET" else {})))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.geturl()
        except urllib.error.HTTPError as e:
            last = (e.code, u)
            if e.code not in (403, 405, 400, 501, 429):
                return last
        except Exception as e:  # DNS, timeout, TLS, refused
            last = (type(e).__name__ + ": " + str(getattr(e, "reason", e))[:80], u)
    return last


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--list-links", action="store_true", help="list URLs found in the README and code (no network)")
    ap.add_argument("--check-links", action="store_true", help="request each URL and report the ones that fail (network)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    root = Path(a.root).resolve()
    if not root.is_dir():
        sys.exit(f"not a folder: {root}")

    files = list(walk(root))
    sizes = {}
    for p in files:
        try:
            sizes[p] = p.stat().st_size
        except OSError:
            sizes[p] = 0
    ext = lambda p: p.suffix.lower()
    code = [p for p in files if ext(p) in CODE_EXT]
    texts = {p: read_text(p) for p in code}

    section("Layout")
    out(f"files: {len(files)}   size: {human(sum(sizes.values()))}   folder: {root}")
    if len(files) > 1000:
        out(f"    NOTE: more than 1,000 files ({len(files)}): openICPSR deposits are limited to 1,000 files")
    dirs = sorted({rel(p.parent, root) for p in files if len(p.relative_to(root).parts) <= 3})
    for d in dirs[:40]:
        out(f"    {d}/")
    hits("files by extension", [f"{n:6d} {e or '(none)'}" for e, n in Counter(ext(p) for p in files).most_common()])

    section("README")
    readmes = [p for p in files if "readme" in p.name.lower().replace("_", "").replace("-", "") and len(p.relative_to(root).parts) <= 3]
    hits("README candidates", [f"{rel(p, root)} ({human(sizes[p])})" for p in readmes])
    top = [p for p in readmes if len(p.relative_to(root).parts) <= 2 and ext(p) in {".md", ".txt", ".pdf", ".docx", ".doc", ".rtf", ".tex", ".html", ""}]
    if len(top) > 1:
        out(f"    NOTE: {len(top)} README files near the root: only one README is allowed; others must be identical copies in another format")
    if readmes and not any(ext(p) in {".md", ".txt", ".pdf"} for p in readmes):
        out("    NOTE: no README in PDF, TXT, or Markdown (other formats may only accompany one of these)")
    readme_like = re.compile(r"(data.?availab|\bdas\b|dcas|availability.?statement|replication.?(instructions|guide|notes)|instructions|how.?to.?(run|replicate)|"
                             r"data.?(access|sources?)|access.?(procedure|instructions)|computational.?requirements|run.?order)", re.I)
    hits("other documents that may hold README information (core content must be in the README)",
         [f"{rel(p, root)} ({human(sizes[p])})" for p in files if p not in readmes and ext(p) in {".md", ".txt", ".pdf", ".docx", ".doc", ".rtf", ".html", ".tex"}
          and readme_like.search(p.stem.replace("_", " ")) and not DEP_DIRS.search(rel(p, root))
          and not any(part.startswith(".") for part in p.relative_to(root).parts)])
    hits("SIVACOR artifacts", [rel(p, root) for p in files if p.name == ".sivacorignore" or p.name.startswith(("stdout-", "stderr-")) or "tro" in p.relative_to(root).parts[:1]])
    hits("replicator artifacts", [rel(p, root) for p in files if p.name in ("REPLICATION.md", "config.do") or "logs_replicator" in p.parts])
    hits("LICENSE files", [rel(p, root) for p in files if p.name.lower().startswith("licen") and len(p.relative_to(root).parts) <= 2])

    pdfs = [p for p in files if ext(p) in {".pdf", ".tex", ".docx"} and p not in readmes and MANUSCRIPT_RX.search(p.stem)
            and not DEP_DIRS.search(rel(p, root)) and not any(part.startswith(".") for part in p.relative_to(root).parts)]
    pdfs += [p for p in files if ext(p) == ".tex" and p not in pdfs and "\\documentclass" in read_text(p, 200_000)[:20_000]]
    hits("possible manuscript or appendix files (read only with the author's permission)", [f"{rel(p, root)} ({human(sizes[p])})" for p in pdfs])

    section("Packages and libraries")
    dep = [p for p in files if DEP_DIRS.search(rel(p, root))]
    dep_dirs = Counter()
    for p in dep:
        parts = rel(p, root).split("/")
        i = next(i for i, part in enumerate(parts) if DEP_DIRS.search("/" + part + "/"))
        dep_dirs["/".join(parts[:i + 1])] += 1
    hits("package folders included in the package (count folder)", [f"{n:6d} {d}/" for d, n in dep_dirs.most_common()])
    hits("compiled, platform-specific files (of packages: do not include, the setup program installs them; of own code: source and build instructions required)",
         [f"{rel(p, root)} ({human(sizes[p])})" for p in files if BINARY_RX.search(p.name) or (not p.suffix and is_executable(p))])
    compiled_src = [p for p in files if ext(p) in {".f", ".f90", ".f95", ".f03", ".f08", ".for", ".c", ".cc", ".cpp", ".cxx", ".cu"}
                    and not DEP_DIRS.search(rel(p, root))]
    build = [p for p in files if p.name.lower() in {"makefile", "gnumakefile", "cmakelists.txt", "meson.build"}
             or re.match(r"(build|compile|make)\w*\.(sh|bat|cmd|ps1)$", p.name, re.I)]
    src_dirs = Counter(p.parent for p in compiled_src)
    hits("folders with compiled source code (Fortran, C, C++, CUDA) (count folder)",
         [f"{n:6d} {rel(d, root)}/  build: {', '.join(rel(b, root) for b in build if b.parent == d or b.parent in d.parents) or 'NONE (Makefile or build script required)'}"
          for d, n in src_dirs.most_common()])
    if dep and len(dep) * 5 > len(files):
        out(f"    NOTE: {len(dep)} of {len(files)} files are in package folders")

    section("Code")
    hits("main-file candidates", [rel(p, root) for p in files if ext(p) not in LOG_EXT and ext(p) in CODE_EXT | {".mk", ""} and re.search(r"(^0+_|main|master|run_?all|runall|^make|^run\b)", p.name, re.I)])
    hits("empty or whitespace-only code files", [rel(p, root) for p in code if not texts[p].strip()])
    per_file = lambda rx, excl=None: [f"{n:6d} {rel(p, root)}" for p, n in sorted(
        ((p, sum(1 for ln in texts[p].splitlines() if rx.search(ln) and not (excl and excl.search(ln)))) for p in code),
        key=lambda t: -t[1]) if n]
    hits("files with drive letters / home directories (count file)", per_file(RX["drive"]))
    hits("files with backslashes in path-like strings, LaTeX lines excluded (count file)", per_file(RX["backslash"], RX["latex"]))

    def lines_matching(rx):
        for p in code:
            for i, ln in enumerate(texts[p].splitlines(), 1):
                if rx.search(ln):
                    yield f"{rel(p, root)}:{i}: {ln.strip()[:140]}"
    hits("cd / setwd / chdir", lines_matching(RX["cd"]))
    hits("install steps (also commented out)", lines_matching(RX["install"]))
    shell_rx = {".do": re.compile(r"^\s*(shell\s|!|winexec\s|rsource\b|python\s*:|python\s+script)", re.I),
                ".ado": re.compile(r"^\s*(shell\s|!|winexec\s)", re.I)}
    other_rx = re.compile(r"(\bsystem\s*\(|os\.system|subprocess\.|system2\s*\(|\bshell\.exec)")
    shell_rx[".ipynb"] = re.compile(r"(os\.system|subprocess\.|^\s*!\w|^\s*%run)")
    def shellouts():
        for p in code:
            rx = shell_rx.get(ext(p), other_rx if ext(p) in {".r", ".rmd", ".py", ".ipynb", ".m", ".jl"} else None)
            if rx is None:
                continue
            for i, ln in enumerate(texts[p].splitlines(), 1):
                if rx.search(ln):
                    yield f"{rel(p, root)}:{i}: {ln.strip()[:140]}"
    hits("shell-outs to other software (shell, !, system, subprocess)", shellouts())
    hits("lock / environment files", [rel(p, root) for p in files if p.name in ("renv.lock", "environment.yml", "Project.toml", "Makefile", "DESCRIPTION", "pyproject.toml") or p.name.startswith("requirements")] +
         sorted({rel(p.parent, root) + "/" for p in files if p.parent.name == "ado"}))
    platforms = {"Google Earth Engine": r"ee\.Initialize|earthengine|ee\.ImageCollection", "Google Cloud / BigQuery": r"bigquery|google\.cloud|googleapis",
                 "Amazon Web Services": r"boto3|s3://|\baws\s", "Web API (key)": r"api_?key", "Downloads from the web": r"requests\.get|httr::GET|download\.file|urlretrieve|copy\s+\"?https?:|wget\s|curl\s|import\s+delimited\s+(using\s+)?\"?https?:|use\s+\"?https?:"}
    plat = []
    for name, rx in platforms.items():
        fl = [rel(p, root) for p in code if re.search(rx, texts[p], re.I)]
        if fl:
            plat.append(f"{name}: {', '.join(fl[:4])}{' ...' if len(fl) > 4 else ''}")
    hits("cloud platforms, APIs and downloads used by the code (must be README requirements; platforms are not trusted archives)", plat)

    section("Data and hygiene")
    hits("files over 100 MB", [f"{rel(p, root)} ({human(sizes[p])})" for p in files if sizes[p] > 100 * 2**20])
    hits("zero-byte files", [rel(p, root) for p in files if sizes[p] == 0])
    hits("hidden files", [rel(p, root) for p in files if any(part.startswith(".") for part in p.relative_to(root).parts)])
    hits("ZIP / archives", [rel(p, root) for p in files if ext(p) in ARCHIVE_EXT])
    hits("__MACOSX folders", sorted({rel(p.parent, root) for p in files if "__MACOSX" in p.parts}))
    hits("log files", [rel(p, root) for p in files if ext(p) in LOG_EXT])
    by_size = defaultdict(list)
    for p in files:
        if sizes[p] > 0:
            by_size[sizes[p]].append(p)
    dups = defaultdict(list)
    for group in by_size.values():
        if len(group) > 1:
            for p in group:
                h = hashlib.md5()
                try:
                    with open(p, "rb") as fh:
                        for chunk in iter(lambda: fh.read(2**20), b""):
                            h.update(chunk)
                except OSError:
                    continue
                dups[h.hexdigest()].append(p)
    hits("duplicate files (same content)", [" = ".join(rel(p, root) for p in g) for g in dups.values() if len(g) > 1])
    hits("data files", [f"{rel(p, root)} ({human(sizes[p])})" for p in files if ext(p) in DATA_EXT])
    # documentation: README candidates plus every text, Word and PDF file (data availability statements, codebooks, ...)
    docs = {p: (text_of_docx(p) if ext(p) == ".docx" else text_of_pdf(p) if ext(p) == ".pdf" else read_text(p, 2_000_000))
            for p in files if p in readmes or ext(p) in TEXT_EXT | {".docx"} or (ext(p) == ".pdf" and sizes[p] < 50 * 2**20)}
    hits("restricted-data words in documentation/code", [rel(p, root) for p, t in list(docs.items()) + list(texts.items()) if RX["restricted"].search(t)])
    pii = []
    for p in files:
        if ext(p) == ".csv":
            try:
                with open(p, encoding="utf-8", errors="ignore") as fh:
                    header = fh.readline(4000)
            except OSError:
                continue
            names = [c.strip().strip('"') for c in re.split(r"[,;\t]", header)]
            flagged = [c for c in names if RX["pii"].search(c)]
            if flagged:
                pii.append(f"{rel(p, root)}: {', '.join(flagged[:8])}")
    hits("CSV variable names that may be personal data", pii)

    section("Data flow (what the programs read, write, and call)")
    out("    Heuristic: names are compared without folder and extension; names built at run time become '*'.")
    data_like = [p for p in files if ext(p) not in CODE_EXT and ext(p) not in LOG_EXT and p not in docs and p not in readmes
                 and not any(part.startswith(".") for part in p.relative_to(root).parts)
                 and not p.name.startswith(("stdout-", "stderr-")) and p.relative_to(root).parts[0] != "tro"]
    dataflow.report({p: texts[p] for p in code}, root, data_like, list(docs.values()),
                    re.compile(r"(^0+_|.*main|.*master|.*run_?all|.*runall|^make|^run\b)", re.I), hits, rel)

    urls = defaultdict(set)
    for p, t in list(docs.items()) + [(p, texts[p]) for p in code]:
        for m in RX["url"].finditer(t):
            u = clean_url(m.group(0))
            if len(u) > 12 and not re.search(r"//(localhost|127\.0\.0\.1|example\.(com|org))", u):
                urls[u].add(rel(p, root))
    section("Links")
    out(f"--- URLs and DOIs found in documentation and code: {len(urls)}")
    if any(ext(p) == ".pdf" for p in docs):
        out("    (in PDF files only link targets and plainly encoded text are found; the list may be incomplete)")
    if a.list_links or a.check_links:
        for u in sorted(urls):
            out(f"    {u}    [{', '.join(sorted(urls[u])[:3])}]")
    if a.check_links and urls:
        with ThreadPoolExecutor(max_workers=8) as ex:
            results = dict(zip(sorted(urls), ex.map(check_url, sorted(urls))))
        bad = [(u, r) for u, r in results.items() if not (isinstance(r[0], int) and r[0] < 400)]
        unsure = [(u, r) for u, r in bad if r[0] in (401, 403, 429)]
        dead = [(u, r) for u, r in bad if (u, r) not in unsure]
        hits("links that failed (status or error, where cited)", [f"{r[0]}  {u}  [{', '.join(sorted(urls[u])[:3])}]" for u, r in dead])
        hits("links refused to automated checks (open by hand)", [f"{r[0]}  {u}" for u, r in unsure])
        moved = [f"{u} -> {r[1]}" for u, r in results.items() if isinstance(r[0], int) and r[0] < 400 and
                 re.sub(r"^https?://(www\.)?", "", r[1]).split("/")[0] != re.sub(r"^https?://(www\.)?", "", u).split("/")[0]
                 and "doi.org" not in u]
        hits("links redirected to another site (check the target is still the right one)", moved)

    out("\nSurvey done. A count of 0 means the check ran and found nothing.")


if __name__ == "__main__":
    main()
