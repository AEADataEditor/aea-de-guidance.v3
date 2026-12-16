"""Data flow of a replication package: what each program reads, writes and calls.

Used by survey.py. Heuristic, standard library only: it parses common read/write
commands in Stata, R, Python, MATLAB, SAS and Julia, and compares file names by
their stem (name without folder and extension), since Stata often omits `.dta`.
Names built at run time (macros, loops, paste0) become wildcards.
"""
import fnmatch
import json
import re
from collections import defaultdict
from pathlib import Path

PROG_EXT = {".do", ".ado", ".r", ".rmd", ".qmd", ".py", ".ipynb", ".m", ".jl", ".sas", ".sh", ".bat", ".ps1"}
PROCESSED = re.compile(r"(clean|final|analysis|analytic|merged?|panel|sample|temp|tmp|_reg|estimat|derived|processed|"
                       r"working|built|prepared|constructed|collapsed|reshaped|combined|master|_out\b|output|_v\d)", re.I)

PFX = r"^\s*(?:(?:cap(?:ture)?|qui(?:etly)?|noi(?:sily)?)\s+)*"
STATA_READ = re.compile(PFX + r"(use|u|merge|append|joinby|cross|import\s+(?:delimited|excel|sas|spss)|insheet|infile|infix|spshape2dta|shp2dta)\b(.*)", re.I)
STATA_WRITE = re.compile(PFX + r"(save|saveold|graph\s+export|gr\s+export|export\s+(?:delimited|excel|sas)|outsheet|esttab|estout|outreg2|putexcel\s+set|texsave|frmttable|file\s+open)\b(.*)", re.I)
STATA_CALL = re.compile(PFX + r"(do|run|include)\s+(.*)", re.I)
R_READ = re.compile(r"\b(read_csv|read\.csv2?|read_dta|read\.dta|read_excel|read_xlsx?|readRDS|read_rds|fread|read_parquet|read_feather|"
                    r"st_read|read_sf|read\.table|read_delim|read_tsv|load|vroom|import|readLines|rast|raster|read_stata|read_sas|read_sav|readr::\w+|haven::read_\w+|readxl::read_\w+)\s*\(", re.I)
R_WRITE = re.compile(r"\b(write_csv|write\.csv2?|saveRDS|write_rds|save|fwrite|write_dta|ggsave|st_write|write_sf|export|write_parquet|writeLines|sink|pdf|png|jpeg|"
                     r"stargazer|modelsummary|gtsave|save_kable|etable|texreg|write\.table|writeRaster)\s*\(", re.I)
PY_READ = re.compile(r"\b(read_csv|read_stata|read_excel|read_parquet|read_pickle|read_feather|read_json|read_table|read_sas|read_spss|read_fwf|"
                     r"load|loadtxt|genfromtxt|read_file|open_dataset|open_rasterio|loadmat|imread)\s*\(", re.I)
PY_WRITE = re.compile(r"\b(to_csv|to_stata|to_parquet|to_pickle|to_excel|to_latex|to_feather|to_file|to_json|savefig|save|savez|savetxt|savemat|to_netcdf|write_image|imwrite)\s*\(", re.I)
M_READ = re.compile(r"\b(load|readtable|readmatrix|xlsread|csvread|dlmread|importdata|imread|readcell)\s*\(", re.I)
M_WRITE = re.compile(r"\b(save|writetable|writematrix|xlswrite|csvwrite|dlmwrite|saveas|print|exportgraphics|imwrite)\s*\(", re.I)
JL_READ = re.compile(r"\b(CSV\.read|CSV\.File|load|readdlm|read_dta|readstat|Arrow\.Table|matread)\s*\(", re.I)
JL_WRITE = re.compile(r"\b(CSV\.write|save|savefig|writedlm|matwrite|Arrow\.write)\s*\(", re.I)
SAS_READ = re.compile(r"\b(?:set|merge)\s+(\w+\.\w+)|\bdatafile\s*=\s*(['\"][^'\"]+['\"])", re.I)
SAS_WRITE = re.compile(r"^\s*data\s+(\w+\.\w+)|\boutfile\s*=\s*(['\"][^'\"]+['\"])", re.I)
DEP_DIR = re.compile(r"(^|/)(ado|plus|personal|stata_packages|site-packages|renv|venv|\.venv|node_modules|libraries)(/|$)", re.I)
QUOTED = re.compile(r"`\"(.*?)\"'|\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'")
DYNAMIC = re.compile(r"`[^']*'|\$\{?\w+\}?|\{[^}]*\}|%\w+%?|\$\w+")


def program_text(p, raw):
    """Source text; for notebooks, only the code cells."""
    if p.suffix.lower() == ".ipynb":
        try:
            nb = json.loads(raw)
            return "\n".join("".join(c.get("source", [])) for c in nb.get("cells", []) if c.get("cell_type") == "code")
        except (ValueError, AttributeError):
            return ""
    return raw


def stem(name, default_ext=""):
    """Comparison key: lower-case base name without extension; run-time parts become '*'."""
    name = DYNAMIC.sub("*", name.strip())
    name = name.strip("\"'`").replace("\\", "/")
    base = name.rstrip("/").split("/")[-1]
    base = re.sub(r"\*+", "*", base).strip()
    if not base or base in ("*", ".", ".."):
        return None
    s = Path(base).stem if "." in base[1:] else base
    return s.lower() or None


def first_arg_stata(rest):
    """Stata: the file after `using`, or the first token/quoted string."""
    m = re.search(r"\busing\s+(.*)", rest, re.I)
    rest = (m.group(1) if m else rest).strip()
    q = QUOTED.match(rest)
    if q:
        return next(g for g in q.groups() if g is not None)
    tok = re.split(r"[\s,]", rest, maxsplit=1)[0]
    return tok or None


def file_args(rest):
    """R/Python/MATLAB/Julia: the quoted strings inside the call; prefer the last that looks like a file name."""
    strings = [next(g for g in m.groups() if g is not None) for m in QUOTED.finditer(rest[:400])]
    files = [s for s in strings if re.search(r"\.[A-Za-z0-9]{1,8}$", s) and not s.startswith("-")]
    return (files or strings[-1:] or [None])[-1]


def analyse(programs, root):
    """programs: {Path: text}. Returns reads, writes, calls as {stem: [where, ...]}."""
    reads, writes = defaultdict(list), defaultdict(list)
    for p, raw in programs.items():
        ext = p.suffix.lower()
        text = program_text(p, raw)
        relp = p.relative_to(root).as_posix()
        if DEP_DIR.search(relp):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s or s.startswith(("*", "//", "#", "%")) and ext not in (".sas",):
                continue
            where = f"{relp}:{i}"
            found_r, found_w = [], []
            if ext in (".do", ".ado"):
                for sv in re.finditer(r"\b(?:saving|save\w*|out\w*|export\w*)\s*\(\s*\"?([^\",)]+?)\"?\s*[,)]", line, re.I):   # saving(), savedata(), savetitle(), outfile(), ...
                    found_w.append((sv.group(1), ".dta"))
                m = re.match(PFX + r"(postfile|regsave|parmest|postutil)\b(.*)", line, re.I)
                if m and "using" in m.group(2):
                    found_w.append((first_arg_stata(m.group(2)), ".dta"))
                m = STATA_WRITE.match(line)
                if m:
                    found_w.append((first_arg_stata(m.group(2)), ".dta" if m.group(1).lower().startswith("save") else ""))
                else:
                    m = STATA_READ.match(line)
                    if m:
                        found_r.append((first_arg_stata(m.group(2)), ".dta"))
            elif ext in (".r", ".rmd", ".qmd"):
                for m in R_WRITE.finditer(line):
                    found_w.append((file_args(line[m.end():]), ""))
                for m in R_READ.finditer(line):
                    found_r.append((file_args(line[m.end():]), ""))
            elif ext in (".py", ".ipynb"):
                for m in re.finditer(r"\bopen\s*\(", line):
                    arg = file_args(line[m.end():])
                    (found_w if re.search(r",\s*(mode\s*=\s*)?['\"][wa]", line[m.end():]) else found_r).append((arg, ""))
                for m in PY_WRITE.finditer(line):
                    found_w.append((file_args(line[m.end():]), ""))
                for m in PY_READ.finditer(line):
                    found_r.append((file_args(line[m.end():]), ""))
            elif ext == ".m":
                for m in M_WRITE.finditer(line):
                    found_w.append((file_args(line[m.end():]), ""))
                for m in M_READ.finditer(line):
                    found_r.append((file_args(line[m.end():]), ""))
            elif ext == ".jl":
                for m in JL_WRITE.finditer(line):
                    found_w.append((file_args(line[m.end():]), ""))
                for m in JL_READ.finditer(line):
                    found_r.append((file_args(line[m.end():]), ""))
            elif ext == ".sas":
                for m in SAS_WRITE.finditer(line):
                    found_w.append(((m.group(1) or m.group(2)).split(".")[-1] if m.group(1) else m.group(2), ""))
                for m in SAS_READ.finditer(line):
                    found_r.append(((m.group(1) or "").split(".")[-1] if m.group(1) else m.group(2), ""))
            for name, _ in found_w:
                k = stem(name) if name else None
                if k:
                    writes[k].append(where)
            for name, _ in found_r:
                k = stem(name) if name else None
                if k and k not in ("data", "file", "x", "df", "date") and specific(k) and ":" not in k:
                    reads[k].append(where)
    return reads, writes


def specific(pattern):
    """A wildcard pattern is used for matching only if it keeps at least 4 literal characters."""
    return len(pattern.replace("*", "").replace("_", "")) >= 4


def matches(key, keys):
    """Does key (possibly with '*') match any of keys (possibly with '*')?"""
    for k in keys:
        if key == k or ("*" in k and specific(k) and fnmatch.fnmatch(key, k)) \
                or ("*" in key and specific(key) and fnmatch.fnmatch(k, key)):
            return True
    return False


def called_programs(programs, root, readme_texts):
    """Programs referenced from another program (do/run/source/include/import/shell) or from a README."""
    names = {p: p.name.lower() for p in programs}
    stems = {p: p.stem.lower() for p in programs}
    called, in_readme = set(), set()
    alltext = {p: program_text(p, t) for p, t in programs.items()}
    for p in programs:
        nm, st = names[p], stems[p]
        word = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(st) + r"(?![A-Za-z0-9_])", re.I)
        for q, t in alltext.items():
            if q == p:
                continue
            low = t.lower()
            if nm in low:
                called.add(p)
                break
            ext = p.suffix.lower()
            if ext in (".do", ".ado") and any(STATA_CALL.match(l) and word.search(l) for l in t.splitlines()):
                called.add(p); break
            if ext == ".ado" and word.search(t):            # ado programs are called by name
                called.add(p); break
            if ext == ".py" and re.search(r"^\s*(from|import)\s[^\n]*\b" + re.escape(st) + r"\b", t, re.M | re.I):
                called.add(p); break
            if ext == ".m" and q.suffix.lower() == ".m" and word.search(t):   # MATLAB functions are called by name
                called.add(p); break
            if ext in (".r", ".jl") and re.search(r"(source|include|sys\.source)\s*\([^)]*" + re.escape(st), t, re.I):
                called.add(p); break
        if any(nm in t.lower() or re.search(r"(?<![A-Za-z0-9_])" + re.escape(st) + r"(?![A-Za-z0-9_])", t, re.I)
               for t in readme_texts):
            in_readme.add(p)
    return called, in_readme


def report(programs, root, data_files, readme_texts, main_re, hits, rel):
    reads, writes = analyse(programs, root)
    provided = defaultdict(list)
    for p in data_files:
        provided[p.stem.lower()].append(rel(p, root))
    wkeys, pkeys = list(writes), list(provided)

    missing = [k for k in reads if not matches(k, wkeys) and not matches(k, pkeys)]
    hits("inputs read by the code that are NOT in the package and NOT created by any program (where read)",
         [f"{k}  [{', '.join(reads[k][:3])}]" for k in sorted(missing)])
    raw = [k for k in reads if not matches(k, wkeys) and matches(k, pkeys)]
    flagged = sorted(raw, key=lambda k: (not PROCESSED.search(k), k))
    hits("inputs provided in the package that NO program creates (names suggesting processed data first)",
         [f"{'PROCESSED? ' if PROCESSED.search(k) else ''}{', '.join(provided.get(k, [k])[:2])}  [read at {reads[k][0]}]" for k in flagged])
    outdir = re.compile(r"(^|/)(outputs?|results?|figures?|tables?|logs?|graphs?|plots?)(/|$)", re.I)
    unread = [k for k in pkeys if not matches(k, list(reads)) and not matches(k, wkeys)
              and not all(outdir.search(f) for f in provided[k])]
    hits("data files in the package that no program reads or writes", [", ".join(provided[k][:2]) for k in sorted(unread)])

    called, in_readme = called_programs(programs, root, readme_texts)
    entry = [p for p in programs if main_re.match(p.name)]
    # installed packages (ado/, stata_packages/, site-packages, renv), package markers and the skill's own files are not orphans
    orphans = [p for p in programs if p not in called and p not in entry and p.suffix.lower() in PROG_EXT
               and p.suffix.lower() != ".ado" and p.name != "__init__.py" and not DEP_DIR.search(rel(p, root))]
    hits("programs that no other program calls (listed in README? / not mentioned)",
         [f"{rel(p, root)}  ({'in README' if p in in_readme else 'NOT in README'})" for p in sorted(orphans, key=lambda p: (p in in_readme, str(p)))])
    return reads, writes
