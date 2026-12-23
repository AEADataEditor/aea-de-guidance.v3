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
# installed packages (Stata ado/plus, R renv, Python environments, ...): not the authors' code
DEP_DIR = re.compile(r"(^|/)(ado|plus|personal|stata_packages|site-packages|renv|venv|\.venv|node_modules|libraries)(/|$)", re.I)
MAIN_RX = re.compile(r"(^0+_|main|master|run_?all|runall|^make|^run\b)", re.I)   # use with .search() on file names
COMMENT = {".do": ("*", "//"), ".ado": ("*", "//"), ".r": ("#",), ".rmd": ("#",), ".qmd": ("#",), ".py": ("#",), ".ipynb": ("#",),
           ".jl": ("#",), ".m": ("%",), ".sas": ()}
# R, Python, MATLAB, Julia: (read call, write call); the file is the call's first argument
CALLS = {".r": (R_READ, R_WRITE), ".rmd": (R_READ, R_WRITE), ".qmd": (R_READ, R_WRITE),
         ".py": (PY_READ, PY_WRITE), ".ipynb": (PY_READ, PY_WRITE), ".m": (M_READ, M_WRITE), ".jl": (JL_READ, JL_WRITE)}
STATA_OPTION_WRITE = re.compile(r"\b(?:saving|save\w*|out\w*|export\w*)\s*\(\s*\"?([^\",)]+?)\"?\s*[,)]", re.I)  # saving(), savedata(), outfile(), ...
STATA_POST = re.compile(PFX + r"(postfile|regsave|parmest|postutil)\b(.*)", re.I)
PY_OPEN = re.compile(r"\bopen\s*\(")
PY_OPEN_WRITE = re.compile(r",\s*(mode\s*=\s*)?['\"][wa]")
M_CMD = re.compile(r"^\s*(load|save)\s+([^\s;(-][^\s;]*)")                       # command syntax: load setup
USING = re.compile(r"\busing\s+(.*)", re.I)
WORDCHAR = re.compile(r"[A-Za-z0-9_]")
FILE_EXT = re.compile(r"\.[A-Za-z0-9]{1,8}$")
NOT_FILES = {"data", "file", "x", "df", "date"}
QUOTED = re.compile(r"`\"(.*?)\"'|\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'")
DYNAMIC = re.compile(r"`[^']*'|\$\{?\w+\}?|\{[^}]*\}|%\w+%?|\$\w+")


def program_text(p, raw):
    """Source text; for notebooks, only the code cells. survey.py converts every program once with this."""
    if p.suffix.lower() == ".ipynb":
        try:
            nb = json.loads(raw)
            return "\n".join("".join(c.get("source", [])) for c in nb.get("cells", []) if c.get("cell_type") == "code")
        except (ValueError, AttributeError):
            return ""
    return raw


def stem(name):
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
    m = USING.search(rest)
    rest = (m.group(1) if m else rest).strip()
    q = QUOTED.match(rest)
    if q:
        return next(g for g in q.groups() if g is not None)
    tok = re.split(r"[\s,]", rest, maxsplit=1)[0]
    return tok or None


def first_argument(rest):
    """Text of the first argument of a call whose '(' was just consumed."""
    depth, quote = 0, None
    for i, ch in enumerate(rest[:400]):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return rest[:i]
            depth -= 1
        elif ch == "," and depth == 0:
            return rest[:i]
    return rest[:400]


def as_pattern(arg):
    """A file name built from pieces (paste0, file.path, [..], +, sprintf) as a pattern: literal pieces kept, the rest '*'."""
    parts, pos = [], 0
    for m in QUOTED.finditer(arg):
        between = arg[pos:m.start()]
        if between.strip().endswith(","):
            parts.append("/")                 # file.path(dir, "x.csv"), fullfile(...), os.path.join(...)
        elif WORDCHAR.search(between.split("(")[-1]):
            parts.append("*")
        parts.append(next(g for g in m.groups() if g is not None))
        pos = m.end()
    if not parts:
        return None
    if WORDCHAR.search(arg[pos:].replace(")", "").replace("]", "")):
        parts.append("*")
    return "".join(parts)


def file_args(rest):
    """R/Python/MATLAB/Julia: the file named by the call; the first argument if it holds a string, otherwise
    the last quoted string on the line that looks like a file name."""
    pat = as_pattern(first_argument(rest))
    if pat and re.search(r"[A-Za-z0-9]", pat):
        return pat
    strings = [next(g for g in m.groups() if g is not None) for m in QUOTED.finditer(rest[:400])]
    files = [s for s in strings if FILE_EXT.search(s) and not s.startswith("-")]
    return (files or [None])[-1]


def analyse(programs, rel):
    """programs: {Path: program text}. Returns reads, writes as {stem: [where, ...]}."""
    reads, writes = defaultdict(list), defaultdict(list)
    for p, text in programs.items():
        ext = p.suffix.lower()
        relp = rel(p)
        if DEP_DIR.search(relp):
            continue
        comment = COMMENT.get(ext, ("*", "//", "#", "%"))
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s or (comment and s.startswith(comment)):
                continue
            found_r, found_w = [], []
            if ext in (".do", ".ado"):
                found_w += [sv.group(1) for sv in STATA_OPTION_WRITE.finditer(line)]
                m = STATA_POST.match(line)
                if m and "using" in m.group(2):
                    found_w.append(first_arg_stata(m.group(2)))
                m = STATA_WRITE.match(line)
                if m:
                    found_w.append(first_arg_stata(m.group(2)))
                else:
                    m = STATA_READ.match(line)
                    if m:
                        found_r.append(first_arg_stata(m.group(2)))
            elif ext in CALLS:
                read_rx, write_rx = CALLS[ext]
                found_w += [file_args(line[m.end():]) for m in write_rx.finditer(line)]
                found_r += [file_args(line[m.end():]) for m in read_rx.finditer(line)]
                if ext in (".py", ".ipynb"):
                    for m in PY_OPEN.finditer(line):
                        (found_w if PY_OPEN_WRITE.search(line[m.end():]) else found_r).append(file_args(line[m.end():]))
                elif ext == ".m":
                    m = M_CMD.match(line)
                    if m:
                        (found_r if m.group(1) == "load" else found_w).append(m.group(2))
            elif ext == ".sas":
                found_w += [m.group(1).split(".")[-1] if m.group(1) else m.group(2) for m in SAS_WRITE.finditer(line)]
                found_r += [m.group(1).split(".")[-1] if m.group(1) else m.group(2) for m in SAS_READ.finditer(line)]
            where = f"{relp}:{i}"
            for k in filter(None, (stem(n) for n in found_w if n)):
                writes[k].append(where)
            for k in filter(None, (stem(n) for n in found_r if n)):
                if k not in NOT_FILES and specific(k) and ":" not in k:
                    reads[k].append(where)
    return reads, writes


def specific(pattern):
    """A wildcard pattern is used for matching only if it keeps at least 4 literal characters."""
    return len(pattern.replace("*", "").replace("_", "")) >= 4


class Names:
    """A set of names, some with '*': does a name (possibly with '*') match one of them?"""

    def __init__(self, keys):
        self.keys = set(keys)
        self.patterns = [re.compile(fnmatch.translate(k)) for k in self.keys if "*" in k and specific(k)]

    def __contains__(self, key):
        if key in self.keys or any(rx.match(key) for rx in self.patterns):
            return True
        if "*" in key and specific(key):
            rx = re.compile(fnmatch.translate(key))
            return any(rx.match(k) for k in self.keys)
        return False


IDENT = re.compile(r"[A-Za-z0-9_]+")
SOURCE_ARGS = re.compile(r"(?:source|include|sys\.source)\s*\(([^)]*)", re.I)
PY_IMPORT = re.compile(r"^\s*(?:from|import)\s[^\n]*", re.M)


def called_programs(programs, rel, readme_texts):
    """Programs referenced from another program (do/run/source/include/import, or by name) or from a README."""
    own = {p: t for p, t in programs.items() if not DEP_DIR.search(rel(p))}
    low = {q: t.lower() for q, t in own.items()}
    words = {q: set(IDENT.findall(t)) for q, t in low.items()}
    stata_calls = {q: set(IDENT.findall(" ".join(l for l in t.splitlines() if STATA_CALL.match(l))))
                   for q, t in low.items() if q.suffix.lower() in (".do", ".ado")}
    py_imports = {q: set(IDENT.findall(" ".join(PY_IMPORT.findall(t)))) for q, t in low.items() if q.suffix.lower() in (".py", ".ipynb")}
    sourced = {q: " ".join(SOURCE_ARGS.findall(t)) for q, t in low.items()}
    docs = "\n".join(readme_texts).lower()
    doc_words = set(IDENT.findall(docs))

    def mentions(text, text_words, st):
        """st appears as a whole word (a regex only when st is not a plain identifier)."""
        if IDENT.fullmatch(st):
            return st in text_words
        return re.search(r"(?<![a-z0-9_])" + re.escape(st) + r"(?![a-z0-9_])", text) is not None

    called, in_readme = set(), set()
    for p in own:
        nm, st, ext = p.name.lower(), p.stem.lower(), p.suffix.lower()
        for q in own:
            if q == p:
                continue
            if (nm in low[q]
                    or (ext in (".do", ".ado") and st in stata_calls.get(q, ()))
                    or (ext == ".ado" and mentions(low[q], words[q], st))                     # ado programs are called by name
                    or (ext == ".py" and st in py_imports.get(q, ()))
                    or (ext == ".m" and q.suffix.lower() == ".m" and mentions(low[q], words[q], st))   # MATLAB functions too
                    or (ext in (".r", ".jl") and st in sourced[q])):
                called.add(p)
                break
        if nm in docs or mentions(docs, doc_words, st):
            in_readme.add(p)
    return called, in_readme


OUTPUT_DIR = re.compile(r"(^|/)(outputs?|results?|figures?|tables?|logs?|graphs?|plots?)(/|$)", re.I)


def report(programs, data_files, readme_texts, hits, rel):
    """programs: {Path: program text}; rel(p): path relative to the package root."""
    reads, writes = analyse(programs, rel)
    provided = defaultdict(list)
    for p in data_files:
        provided[p.stem.lower()].append(rel(p))
    written, given, read = Names(writes), Names(provided), Names(reads)

    missing = [k for k in reads if k not in written and k not in given]
    hits("inputs read by the code that are NOT in the package and NOT created by any program (where read)",
         [f"{k}  [{', '.join(reads[k][:3])}]" for k in sorted(missing)])
    raw = [k for k in reads if k not in written and k in given]
    flagged = sorted(raw, key=lambda k: (not PROCESSED.search(k), k))
    hits("inputs provided in the package that NO program creates (names suggesting processed data first)",
         [f"{'PROCESSED? ' if PROCESSED.search(k) else ''}{', '.join(provided.get(k, [k])[:2])}  [read at {reads[k][0]}]" for k in flagged])
    unread = [k for k in provided if k not in read and k not in written and not all(OUTPUT_DIR.search(f) for f in provided[k])]
    hits("data files in the package that no program reads or writes", [", ".join(provided[k][:2]) for k in sorted(unread)])

    hits("MATLAB functions called but defined neither in the package nor in common MATLAB (missing helper, toolbox, or variable: check)",
         matlab_unknown_functions(programs, rel))

    called, in_readme = called_programs(programs, rel, readme_texts)
    # installed packages, package markers and ado programs (called by name) are not orphans
    orphans = [p for p in programs if p not in called and not MAIN_RX.search(p.name) and p.suffix.lower() in PROG_EXT
               and p.suffix.lower() != ".ado" and p.name != "__init__.py" and not DEP_DIR.search(rel(p))]
    hits("programs that no other program calls (listed in README? / not mentioned)",
         [f"{rel(p)}  ({'in README' if p in in_readme else 'NOT in README'})" for p in sorted(orphans, key=lambda p: (p in in_readme, str(p)))])


# Common MATLAB functions (base MATLAB and frequently used toolboxes); anything else that is
# called but not defined in the package is listed for checking.
MATLAB_BUILTIN = set("""
abs accumarray acos acosh addpath all and any arrayfun asin asinh assert atan atan2 atanh axes axis bar barh bitand blkdiag
bsxfun cat ceil cell cell2mat cellfun char chol circshift class clc clear clf close colon colorbar colormap columns cond conj
contains containers cos cosh cov cummax cummin cumprod cumsum datenum datestr datetime deal deblank det diag diff disp display
double eig eps erf erfc erfinv error eval exist exp expm eye false fclose feof feval fflush fgetl fieldnames figure fileparts
find fix fliplr flipud floor fmincon fminbnd fminsearch fminunc fopen fprintf fread fsolve fullfile function fwrite fzero gamma
gammainc gammaln gca gcf get getfield grid gradient hist histc histcounts histogram hold horzcat ifelse imag ind2sub inf
input int2str int8 int16 int32 int64 integral interp1 interp2 interpn intersect inv ipermute isa iscell ischar iscolumn isdeployed
isempty isequal isfield isfinite isfolder isinf isinteger islogical ismember isnan isnumeric isreal isrow isscalar issorted
isspace isstruct isvector kron legend length line linsolve linspace log log10 log1p log2 logical lower lsqnonlin lu max mean
median meshgrid min mkdir mod mvnrnd nan nanmax nanmean nanmin nanstd nansum nargin nargout nchoosek ndgrid ndims nnz norm
normcdf normest norminv normpdf not num2cell num2str numel ones optimoptions optimset or orth parfor pause permute pinv plot
plot3 polyfit polyval power prctile prod qr quantile quad rand randi randn randperm rank rat rcond real regexp regexprep rem
repmat reshape rethrow return rmfield rng round rows scatter set setdiff setfield sign sin single sinh size sort sortrows
sparse speye spline sprintf sqrt squeeze std strcat strcmp strcmpi strfind string strjoin strrep strsplit strtrim struct
structfun sub2ind subplot sum surf svd tan tanh text tic title toc trace transpose trapz tril triu true uint8 uint16 uint32
uint64 union unique upper var vertcat warning while xlabel xlim ylabel ylim zeros zlabel zlim fminsearchbnd quadgk ode45 ode15s
ode23 polyder roots fft ifft conv filter interp1q ksdensity mvnpdf mvncdf chi2inv chi2cdf tinv tcdf finv fcdf betainv betacdf
gaminv gamcdf exprnd unifrnd normrnd binornd poissrnd randsample regress fitlm lsqcurvefit lsqlin quadprog linprog
expint legendre besselj kmeans pdist tabulate table readtable writetable array2table cell2table table2array height width
categorical datetime duration seconds minutes hours days years calendarDuration print saveas exportgraphics drawnow axis
box shading view camlight lighting patch fill area errorbar semilogx semilogy loglog yyaxis xticks yticks xticklabels
yticklabels xtickangle annotation suptitle sgtitle tiledlayout nexttile hline vline sum cumtrapz floor iscellstr validatestring
inputParser varargin varargout nargchk narginchk nargoutchk isprop isobject methods properties exist which cd pwd dir ls delete
rmdir movefile copyfile tempdir tempname getenv setenv system dos unix computer ver version verLessThan parpool gcp batch
fetchOutputs distributed gather gpuArray containers keys values isKey remove try catch end if else elseif for switch case
otherwise break continue global persistent clearvars who whos load save mat2str str2num str2double num2str int2str dec2bin
bin2dec hex2dec dec2hex fix idivide mat2cell histc unique ismembertol uniquetol floor ceil max min cummax isdiag issymmetric
null kron trace expm logm sqrtm funm lyap dlyap qz schur hess balance gsvd eigs svds lsqr pcg gmres bicgstab spalloc spones
nonzeros spfun full issparse sprand sprandn
""".split())


ASSIGN = re.compile(r"(?<![\w.])(\w+)\s*(?:\([^)=]*\))?\s*=(?!=)")
TOOLBOX = re.compile(r"^((gam|beta|norm|logn|exp|unif|bino|pois|chi2|t|f|wbl|ev|gev|gp|nbin|geo|hyge|rayl|ncx2|nct|ncf|mvn|mvt)(pdf|cdf|inv|rnd|stat|fit|like)|"
                     r"(read|write)(table|matrix|cell|timetable|struct|lines)|import\w*|export\w*|str\w+|is\w+|num\w+|fit\w*|plot\w*)$", re.I)


def matlab_unknown_functions(programs, rel):
    """Names called like functions in .m files that the package does not define and MATLAB does not provide (heuristic)."""
    mfiles = {p: t for p, t in programs.items() if p.suffix.lower() == ".m"}
    if not mfiles:
        return []
    defined = {p.stem.lower() for p in programs}
    for t in mfiles.values():
        defined |= {m.lower() for m in re.findall(r"^\s*function\s+(?:\[?[^=\n]*\]?\s*=\s*)?(\w+)", t, re.M)}
    shared = set()                     # scripts share one workspace: variables set or loaded anywhere
    for t in mfiles.values():
        shared |= {m.lower() for m in ASSIGN.findall(t)}
        shared |= {w.lower() for ln in re.findall(r"^\s*(?:load|global)\s+([^\n;%(]*)", t, re.M) for w in ln.split()}
        shared |= {Path(s).stem.lower() for s in re.findall(r"load\s*\(\s*'([^']+)'", t)}
    unknown = defaultdict(list)
    for p, t in mfiles.items():
        code = "\n".join(re.sub(r"%.*$", "", re.sub(r"'[^'\n]*'", "''", ln)) for ln in t.splitlines())
        local = {m.lower() for m in ASSIGN.findall(code)}
        local |= {m.lower() for m in re.findall(r"^\s*for\s+(\w+)", code, re.M)}
        for fl in re.findall(r"^\s*function\s+(.*)$", code, re.M):
            local |= {w.lower() for w in re.findall(r"\w+", fl)}
        for m in re.findall(r"@\s*\(([^)]*)\)", code):              # anonymous functions: @(x, y) ...
            local |= {w.lower() for w in re.findall(r"\w+", m)}
        for m in re.findall(r"\[([^\]=]*)\]\s*=(?!=)", code):      # [a, b] = ...
            local |= {w.lower() for w in re.findall(r"\w+", m)}
        local |= {w.lower() for ln in re.findall(r"^\s*(?:load|global)\s+([^\n;(]*)", code, re.M) for w in ln.split()[1:]}
        calls = re.findall(r"(?<![\w.'])([A-Za-z]\w*)\s*\(", code)
        calls += re.findall(r"^\s*([A-Za-z]\w*)\s*;?\s*$", code, re.M)        # command-form call of a script
        where = rel(p)
        for c in calls:
            k = c.lower()
            if k in defined or k in local or k in shared or k in MATLAB_BUILTIN or TOOLBOX.match(k):
                continue
            if where not in unknown[c]:
                unknown[c].append(where)
    return [f"{c}  [{', '.join(sorted(set(w))[:3])}]" for c, w in sorted(unknown.items())]
