#!/usr/bin/env bash
# Read-only survey of a replication package, for the aea-replication-package skill.
# Usage: bash survey.sh [PACKAGE_ROOT]
# Prints counts and the first hits of each check; changes nothing.
# It does not open data files (only names and sizes).

root="${1:-.}"
cd "$root" || { echo "cannot cd to $root"; exit 1; }
N=15   # hits shown per check
CODE=(--include=*.do --include=*.ado --include=*.R --include=*.r --include=*.Rmd --include=*.py --include=*.ipynb
      --include=*.m --include=*.jl --include=*.sas --include=*.sh --include=*.f90 --include=*.f --include=*.c --include=*.cpp)

section() { printf '\n=== %s ===\n' "$1"; }
hits() {  # label, then a command producing lines
  local label="$1"; shift
  local out; out="$("$@" 2>/dev/null)"
  local n=0; [ -n "$out" ] && n=$(printf '%s\n' "$out" | wc -l)
  printf -- '--- %s: %s\n' "$label" "$n"
  [ "$n" -gt 0 ] && printf '%s\n' "$out" | head -n "$N"
}

section "Layout"
echo "files: $(find . -type f | wc -l)   size: $(du -sh . 2>/dev/null | cut -f1)"
find . -maxdepth 2 -type d | sort | head -n 40
hits "files by extension" sh -c "find . -type f | sed -n 's/.*\.\([A-Za-z0-9]*\)$/\1/p' | sort | uniq -c | sort -rn"

section "README"
hits "README candidates" find . -maxdepth 3 -type f -iname '*read*me*'
hits "SIVACOR artifacts" find . -maxdepth 2 \( -name 'tro' -o -name 'stdout-*' -o -name 'stderr-*' -o -name '.sivacorignore' \)
hits "replicator artifacts" find . -maxdepth 3 \( -name 'REPLICATION.md' -o -name 'logs_replicator' -o -name 'config.do' \)
hits "LICENSE files" find . -maxdepth 2 -type f -iname 'licen*'

section "Code"
hits "main-file candidates" find . -type f \( -iname 'main*' -o -iname 'master*' -o -iname 'run_all*' -o -iname 'runall*' -o -iname '00_*' \) -not -iname '*.log'
hits "empty or whitespace-only code files" sh -c "find . -type f \( -name '*.do' -o -name '*.R' -o -name '*.py' -o -name '*.m' -o -name '*.sas' -o -name '*.jl' \) -print0 | xargs -0 -r grep -L '[^[:space:]]'"
# Path checks report hits per file: notebooks can repeat a path thousands of
# times in their stored output.
drive_paths() {
  grep -rcE "${CODE[@]}" '(^|[^A-Za-z0-9])[A-Za-z]:(\\|/[^/])|/Users/|/home/|["'"'"' ]~/' . | grep -v ':0$'
}
backslash_paths() {
  grep -rnE "${CODE[@]}" '"[^"]*\\[A-Za-z0-9_.$]' . \
    | grep -vE '\\(midrule|toprule|bottomrule|hline|cline|multicolumn|textbf|textit|emph|begin|end|item|cr|tabularnewline|_|%|\\)' \
    | cut -d: -f1 | sort | uniq -c | sort -rn
}
hits "files with drive letters / home directories (file:count)" drive_paths
hits "files with backslashes in path-like strings, LaTeX lines excluded (count file)" backslash_paths
hits "cd / setwd / chdir" grep -rnE "${CODE[@]}" '^\s*(cd |setwd\(|os\.chdir|cd\()' .
hits "install steps (also commented out)" grep -rnE "${CODE[@]}" '(ssc install|net install|install\.packages|remotes::install|devtools::install|pip install|conda install|Pkg\.add)' .
hits "shell-outs (shell, !, system)" grep -rnE "${CODE[@]}" '^\s*(shell |!|winexec |system\()' .
hits "lock / environment files" find . -maxdepth 3 \( -name 'renv.lock' -o -name 'requirements*.txt' -o -name 'environment.yml' -o -name 'Project.toml' -o -name 'Makefile' -o -type d -name ado \)
hits "cloud platforms / APIs in code" grep -rnliE "${CODE[@]}" '(ee\.Initialize|earthengine|googleapis|boto3|bigquery|api_key|apikey|requests\.get|httr::GET|download\.file|copy http|wget |curl )' .

section "Data and hygiene"
hits "files over 100 MB" find . -type f -size +100M
hits "zero-byte files" find . -type f -empty
hits "hidden files" find . -name '.*' -type f
hits "ZIP / archives" find . -type f \( -iname '*.zip' -o -iname '*.7z' -o -iname '*.tar*' -o -iname '*.gz' -o -iname '*.rar' \)
hits "__MACOSX folders" find . -type d -name '__MACOSX'
hits "log files" find . -type f \( -name '*.log' -o -name '*.smcl' -o -name '*.Rout' \)
hits "duplicate files (same content)" sh -c "find . -type f -size +0 -exec md5sum {} + | sort | uniq -w32 -D"
hits "data files" find . -type f \( -iname '*.dta' -o -iname '*.csv' -o -iname '*.rds' -o -iname '*.rda' -o -iname '*.RData' -o -iname '*.parquet' -o -iname '*.xlsx' -o -iname '*.xls' -o -iname '*.sav' -o -iname '*.sas7bdat' -o -iname '*.mat' -o -iname '*.shp' -o -iname '*.tif' -o -iname '*.json' \)
hits "restricted-data words in README/code" grep -rnliE --include=*.md --include=*.txt "${CODE[@]}" '(confidential|restricted|proprietary|not included|not provided|available (up)?on request|data use agreement|DUA|enclave|secure server|RDC|FSRDC)' .
hits "CSV header lines with possible PII names" sh -c "find . -type f -iname '*.csv' -size -500M -print0 | xargs -0 -r -I{} sh -c 'h=\$(head -c 4000 \"{}\" | head -n 1); printf \"%s: %s\n\" \"{}\" \"\$h\"' | grep -iE '(name|address|street|birth|dob|ssn|social.?sec|email|phone|zip|latitude|longitude|ip_?addr)'"

echo
echo "Survey done. Counts of 0 mean the check ran and found nothing."
