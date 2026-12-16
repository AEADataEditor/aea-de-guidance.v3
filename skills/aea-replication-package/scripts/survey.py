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
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True  # keep the skill folder clean
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dataflow  # noqa: E402

N = 15  # hits shown per check
COMPILED_EXT = {".f", ".f90", ".f95", ".f03", ".f08", ".for", ".c", ".cc", ".cpp", ".cxx", ".cu"}
CODE_EXT = dataflow.PROG_EXT | COMPILED_EXT | {".h", ".gms", ".mod", ".sps", ".js"}
TEXT_EXT = {".md", ".txt", ".tex", ".html", ".htm", ".rst"}
DOC_EXT = TEXT_EXT | {".pdf", ".docx", ".doc", ".rtf"}
DATA_EXT = {".dta", ".csv", ".rds", ".rda", ".rdata", ".parquet", ".xlsx", ".xls", ".sav",
            ".sas7bdat", ".mat", ".shp", ".tif", ".tiff", ".json", ".feather", ".gpkg", ".nc"}
ARCHIVE_EXT = {".zip", ".7z", ".tar", ".gz", ".tgz", ".rar", ".bz2", ".xz"}
LOG_EXT = {".log", ".smcl", ".rout"}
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
    "restricted": re.compile(r"(confidential|restricted|proprietary|not included|not provided|available (up)?on request|data use agreement|\bDUA\b|enclave|secure server|\bF?RDC\b)", re.I),
    "pii": re.compile(r"(name|address|street|birth|\bdob\b|ssn|social.?sec|e-?mail|phone|\bzip\b|latitude|longitude|ip_?addr)", re.I),
    "url": re.compile(r"(https?://[^\s<>\"'`)\]}|\\]+|\bdoi:\s*10\.\d{4,9}/[^\s<>\"'`)\]}]+)", re.I),
}
# shell-outs to other software, by language
OTHER_SHELL = re.compile(r"(\bsystem\s*\(|os\.system|subprocess\.|system2\s*\(|\bshell\.exec)")
SHELL_RX = {".do": re.compile(r"^\s*(shell\s|!|winexec\s|rsource\b|python\s*:|python\s+script)", re.I),
            ".ado": re.compile(r"^\s*(shell\s|!|winexec\s)", re.I),
            ".ipynb": re.compile(r"(os\.system|subprocess\.|^\s*!\w|^\s*%run)"),
            ".r": OTHER_SHELL, ".rmd": OTHER_SHELL, ".py": OTHER_SHELL, ".m": OTHER_SHELL, ".jl": OTHER_SHELL}
PLATFORMS = {"Google Earth Engine": r"ee\.Initialize|earthengine|ee\.ImageCollection", "Google Cloud / BigQuery": r"bigquery|google\.cloud|googleapis",
             "Amazon Web Services": r"boto3|s3://|\baws\s", "Web API (key)": r"api_?key",
             "Downloads from the web": r"requests\.get|httr::GET|download\.file|urlretrieve|copy\s+\"?https?:|wget\s|curl\s|import\s+delimited\s+(using\s+)?\"?https?:|use\s+\"?https?:"}
README_LIKE = re.compile(r"(data.?availab|\bdas\b|dcas|availability.?statement|replication.?(instructions|guide|notes)|instructions|how.?to.?(run|replicate)|"
                         r"data.?(access|sources?)|access.?(procedure|instructions)|computational.?requirements|run.?order)", re.I)
BUILD_FILES = {"makefile", "gnumakefile", "cmakelists.txt", "meson.build"}
BUILD_SCRIPT = re.compile(r"(build|compile|make)\w*\.(sh|bat|cmd|ps1)$", re.I)
LOCK_FILES = {"renv.lock", "environment.yml", "Project.toml", "Makefile", "DESCRIPTION", "pyproject.toml"}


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


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def text_of_docx(p):
    """Paragraph text and hyperlink targets of a Word file."""
    try:
        with zipfile.ZipFile(p) as z:
            doc = ET.fromstring(z.read("word/document.xml"))
            rels = ET.fromstring(z.read("word/_rels/document.xml.rels")) if "word/_rels/document.xml.rels" in z.namelist() else None
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError):
        return ""
    paras = ["".join(t.text or "" for t in para.iter(W + "t")) for para in doc.iter(W + "p")]
    targets = [r.get("Target", "") for r in rels] if rels is not None else []
    return "\n".join(paras) + "\n" + " ".join(u for u in targets if u.startswith(("http://", "https://")))


def text_of_pdf(p):
    """Link targets and visible URLs from a PDF, without external tools. May be incomplete."""
    try:
        raw = p.read_bytes()
    except OSError:
        return ""
    parts = [m.decode("latin-1") for m in re.findall(rb"/URI\s*\(([^)]*)\)", raw)]
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        if re.search(rb"/Image|/Length1|/FontFile", raw[max(0, m.start() - 300):m.start()]):
            continue                                         # images and fonts hold no text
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


def host(u):
    return re.sub(r"^www\.", "", urlsplit(u).hostname or "")


def file_hash(p, part=None):
    """MD5 of a file, or of its first and last `part` bytes."""
    h = hashlib.md5()
    with open(p, "rb") as fh:
        if part:
            h.update(fh.read(part))
            fh.seek(max(0, os.fstat(fh.fileno()).st_size - part))
            h.update(fh.read(part))
        else:
            for chunk in iter(lambda: fh.read(2**20), b""):
                h.update(chunk)
    return h.hexdigest()


def duplicates(files, sizes):
    """Groups of files with the same content: same size, then same first/last 64 KB, then same MD5."""
    groups = defaultdict(list)
    for p in files:
        if sizes[p] > 0:
            groups[sizes[p]].append(p)
    for part in (64 * 1024, None):
        refined = defaultdict(list)
        for key, group in groups.items():
            if len(group) > 1:
                for p in group:
                    try:
                        refined[(key, file_hash(p, part))].append(p)
                    except OSError:
                        pass
        groups = refined
    return [g for g in groups.values() if len(g) > 1]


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

    # every file classified once: relative path, depth, size, hidden, in a package folder
    files = list(walk(root))
    R = {p: p.relative_to(root).as_posix() for p in files}
    rel = lambda p: R[p] if p in R else p.relative_to(root).as_posix()
    depth = lambda p: R[p].count("/") + 1
    sizes = {}
    for p in files:
        try:
            sizes[p] = p.stat().st_size
        except OSError:
            sizes[p] = 0
    ext = lambda p: p.suffix.lower()
    hidden = {p for p in files if any(part.startswith(".") for part in R[p].split("/"))}
    in_dep = {p for p in files if dataflow.DEP_DIR.search(R[p])}
    sized = lambda p: f"{R[p]} ({human(sizes[p])})"

    code = [p for p in files if ext(p) in CODE_EXT]
    texts = {p: dataflow.program_text(p, read_text(p)) for p in code}       # notebooks: code cells only
    own = [p for p in code if p not in in_dep]                               # the authors' code, not installed packages
    lines = {p: texts[p].splitlines() for p in own}
    readmes = [p for p in files if "readme" in p.name.lower().replace("_", "").replace("-", "") and depth(p) <= 3]
    # documentation: README candidates plus every text, Word and PDF file (data availability statements, codebooks, ...)
    docs = {p: (text_of_docx(p) if ext(p) == ".docx" else text_of_pdf(p) if ext(p) == ".pdf" else read_text(p, 2_000_000))
            for p in files if p in readmes or ext(p) in TEXT_EXT | {".docx"} or (ext(p) == ".pdf" and sizes[p] < 50 * 2**20)}
    sivacor = lambda p: p.name.startswith(("stdout-", "stderr-")) or R[p].split("/")[0] == "tro"

    section("Layout")
    out(f"files: {len(files)}   size: {human(sum(sizes.values()))}   folder: {root}")
    if len(files) > 1000:
        out(f"    NOTE: more than 1,000 files ({len(files)}): openICPSR deposits are limited to 1,000 files")
    for d in sorted({rel(p.parent) for p in files if depth(p) <= 3})[:40]:
        out(f"    {d}/")
    hits("files by extension", [f"{n:6d} {e or '(none)'}" for e, n in Counter(ext(p) for p in files).most_common()])

    section("README")
    hits("README candidates", [sized(p) for p in readmes])
    top = [p for p in readmes if depth(p) <= 2 and ext(p) in DOC_EXT | {".html", ""}]
    if len(top) > 1:
        out(f"    NOTE: {len(top)} README files near the root: only one README is allowed; others must be identical copies in another format")
    if readmes and not any(ext(p) in {".md", ".txt", ".pdf"} for p in readmes):
        out("    NOTE: no README in PDF, TXT, or Markdown (other formats may only accompany one of these)")
    hits("other documents that may hold README information (core content must be in the README)",
         [sized(p) for p in files if p not in readmes and ext(p) in DOC_EXT | {".html"} and README_LIKE.search(p.stem.replace("_", " "))
          and p not in in_dep and p not in hidden])
    hits("SIVACOR artifacts", [R[p] for p in files if p.name == ".sivacorignore" or sivacor(p)])
    hits("replicator artifacts", [R[p] for p in files if p.name in ("REPLICATION.md", "config.do") or "logs_replicator" in p.parts])
    hits("LICENSE files", [R[p] for p in files if p.name.lower().startswith("licen") and depth(p) <= 2])
    manuscripts = [p for p in files if ext(p) in {".pdf", ".tex", ".docx"} and p not in readmes and p not in in_dep and p not in hidden
                   and (MANUSCRIPT_RX.search(p.stem) or (ext(p) == ".tex" and "\\documentclass" in docs.get(p, "")[:20_000]))]
    hits("possible manuscript or appendix files (read only with the author's permission)", [sized(p) for p in manuscripts])

    section("Packages and libraries")
    dep_dirs = Counter(R[p][:dataflow.DEP_DIR.search(R[p]).end()].rstrip("/") for p in in_dep)
    hits("package folders included in the package (count folder)", [f"{n:6d} {d}/" for d, n in dep_dirs.most_common()])
    hits("compiled, platform-specific files (of packages: do not include, the setup program installs them; of own code: source and build instructions required)",
         [sized(p) for p in files if BINARY_RX.search(p.name) or (not p.suffix and is_executable(p))])
    build = [p for p in files if p.name.lower() in BUILD_FILES or BUILD_SCRIPT.match(p.name)]
    src_dirs = Counter(p.parent for p in files if ext(p) in COMPILED_EXT and p not in in_dep)
    hits("folders with compiled source code (Fortran, C, C++, CUDA) (count folder)",
         [f"{n:6d} {rel(d)}/  build: {', '.join(R[b] for b in build if b.parent == d or b.parent in d.parents) or 'NONE (Makefile or build script required)'}"
          for d, n in src_dirs.most_common()])
    if in_dep and len(in_dep) * 5 > len(files):
        out(f"    NOTE: {len(in_dep)} of {len(files)} files are in package folders")

    section("Code")
    hits("main-file candidates", [R[p] for p in files if p not in in_dep and ext(p) not in LOG_EXT and ext(p) in CODE_EXT | {".mk", ""}
                                  and dataflow.MAIN_RX.search(p.name)])
    hits("empty or whitespace-only code files", [R[p] for p in own if not texts[p].strip()])

    def per_file(rx, excl=None):
        counts = ((p, sum(1 for ln in lines[p] if rx.search(ln) and not (excl and excl.search(ln)))) for p in own)
        return [f"{n:6d} {R[p]}" for p, n in sorted(counts, key=lambda t: -t[1]) if n]

    def lines_matching(rx_for):
        for p in own:
            rx = rx_for(p)
            for i, ln in enumerate(lines[p], 1) if rx else ():
                if rx.search(ln):
                    yield f"{R[p]}:{i}: {ln.strip()[:140]}"

    hits("files with drive letters / home directories (count file)", per_file(RX["drive"]))
    hits("files with backslashes in path-like strings, LaTeX lines excluded (count file)", per_file(RX["backslash"], RX["latex"]))
    hits("cd / setwd / chdir", lines_matching(lambda p: RX["cd"]))
    hits("install steps (also commented out)", lines_matching(lambda p: RX["install"]))
    hits("shell-outs to other software (shell, !, system, subprocess)", lines_matching(lambda p: SHELL_RX.get(ext(p))))
    hits("lock / environment files", [R[p] for p in files if p.name in LOCK_FILES or p.name.startswith("requirements")] +
         sorted({rel(p.parent) + "/" for p in files if p.parent.name == "ado"}))
    plat = []
    for name, rx in PLATFORMS.items():
        fl = [R[p] for p in own if re.search(rx, texts[p], re.I)]
        if fl:
            plat.append(f"{name}: {', '.join(fl[:4])}{' ...' if len(fl) > 4 else ''}")
    hits("cloud platforms, APIs and downloads used by the code (must be README requirements; platforms are not trusted archives)", plat)

    section("Data and hygiene")
    hits("files over 100 MB", [sized(p) for p in files if sizes[p] > 100 * 2**20])
    hits("zero-byte files", [R[p] for p in files if sizes[p] == 0])
    hits("hidden files", [R[p] for p in files if p in hidden])
    hits("ZIP / archives", [R[p] for p in files if ext(p) in ARCHIVE_EXT])
    hits("__MACOSX folders", sorted({rel(p.parent) for p in files if "__MACOSX" in p.parts}))
    hits("log files", [R[p] for p in files if ext(p) in LOG_EXT])
    hits("duplicate files (same content)", [" = ".join(R[p] for p in g) for g in duplicates(files, sizes)])
    hits("data files", [sized(p) for p in files if ext(p) in DATA_EXT])
    hits("restricted-data words in documentation/code", [R[p] for p, t in list(docs.items()) + [(p, texts[p]) for p in own] if RX["restricted"].search(t)])
    pii = []
    for p in (p for p in files if ext(p) == ".csv"):
        try:
            with open(p, encoding="utf-8", errors="ignore") as fh:
                header = fh.readline(4000)
        except OSError:
            continue
        flagged = [c for c in (c.strip().strip('"') for c in re.split(r"[,;\t]", header)) if RX["pii"].search(c)]
        if flagged:
            pii.append(f"{R[p]}: {', '.join(flagged[:8])}")
    hits("CSV variable names that may be personal data", pii)

    section("Data flow (what the programs read, write, and call)")
    out("    Heuristic: names are compared without folder and extension; names built at run time become '*'.")
    data_like = [p for p in files if ext(p) not in CODE_EXT and ext(p) not in LOG_EXT and p not in docs and p not in readmes
                 and p not in hidden and not sivacor(p)]
    dataflow.report(texts, data_like, list(docs.values()), hits, rel)

    urls = defaultdict(set)
    for p, t in list(docs.items()) + [(p, texts[p]) for p in own]:
        for m in RX["url"].finditer(t):
            u = clean_url(m.group(0))
            if len(u) > 12 and not re.search(r"//(localhost|127\.0\.0\.1|example\.(com|org))", u):
                urls[u].add(R[p])
    section("Links")
    out(f"--- URLs and DOIs found in documentation and code: {len(urls)}")
    if any(ext(p) == ".pdf" for p in docs):
        out("    (in PDF files only link targets and plainly encoded text are found; the list may be incomplete)")
    if a.list_links or a.check_links:
        for u in sorted(urls):
            out(f"    {u}    [{', '.join(sorted(urls[u])[:3])}]")
    if a.check_links and urls:
        with ThreadPoolExecutor(max_workers=16) as ex:
            results = dict(zip(sorted(urls), ex.map(check_url, sorted(urls))))
        ok = lambda r: isinstance(r[0], int) and r[0] < 400
        refused = (401, 403, 429)
        hits("links that failed (status or error, where cited)",
             [f"{r[0]}  {u}  [{', '.join(sorted(urls[u])[:3])}]" for u, r in results.items() if not ok(r) and r[0] not in refused])
        hits("links refused to automated checks (open by hand)", [f"{r[0]}  {u}" for u, r in results.items() if r[0] in refused])
        hits("links redirected to another site (check the target is still the right one)",
             [f"{u} -> {r[1]}" for u, r in results.items() if ok(r) and host(r[1]) != host(u) and "doi.org" not in u])

    out("\nSurvey done. A count of 0 means the check ran and found nothing.")


if __name__ == "__main__":
    main()
