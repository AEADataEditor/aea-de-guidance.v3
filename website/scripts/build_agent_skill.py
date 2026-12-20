#!/usr/bin/env python3
"""Generate the agent skill's reference files from the guidance pages.

The skill lives at ../skills/aea-replication-package/ (relative to the Quarto
project, i.e. website/). SKILL.md is written by hand; everything in its
references/ folder is generated here from the .qmd pages, so the skill and the
website never disagree.

Run from website/ (Quarto runs it as a post-render step):

    python3 scripts/build_agent_skill.py           # regenerate references/
    python3 scripts/build_agent_skill.py --check   # fail if references/ is stale

When Quarto runs it (QUARTO_PROJECT_OUTPUT_DIR is set), it also publishes the
skill under <output>/agents/aea-replication-package/ and as a ZIP file.
"""

import os
import re
import shutil
import sys
from pathlib import Path

WEBSITE = Path(__file__).resolve().parent.parent
SKILL_NAME = "aea-replication-package"
SKILL = WEBSITE.parent / "skills" / SKILL_NAME
REFS = SKILL / "references"


# Production URL, fixed on purpose: PR builds rewrite site-url in _quarto.yml to
# the preview deployment, but the committed references must not change with it.
SITE = "https://aeadataeditor.github.io/aea-de-guidance.v3/"

# reference file -> (one-line description, [source pages, without .qmd])
REFERENCES = {
    "code-checklist.md": (
        "The AEA checklist for preparing code for computational verification (steps 1-5, finalize, submit), with the detailed overview.",
        ["preparing-replication-package", "preparing-replication-package-details"]),
    "readme.md": (
        "Required README contents (template README), and finalizing the README with computational requirements and runtime.",
        ["prepare-readme", "prepare-readme-auxiliary", "preparing-replication-package-finalize"]),
    "data-citations.md": (
        "What and where to cite, data availability statements, citing your own deposit, many data sources.",
        ["prepare-data-citations", "faq/cite-own-data-code", "faq/many-data-sources-citations", "faq/doi-openicpsr-deposit"]),
    "code-completeness.md": (
        "All code must be included (raw data to displays), native formats, no manual steps; what to assume about the replicator.",
        ["prepare-code", "prepare-replicator"]),
    "package-structure.md": (
        "Directory structure, more than 1,000 files, confidential-data layout, separate deposits, __MACOSX folders.",
        ["prepare-structure", "faq/keep-directory-structure", "faq/more-than-1000-files", "faq/macosx-folder"]),
    "main-file.md": (
        "Step 1: a single main file that runs everything, and creating directories programmatically.",
        ["preparing-replication-package-step1"]),
    "paths.md": (
        "Step 2: relative paths from one root directory, and file-name case.",
        ["preparing-replication-package-step2"]),
    "dependencies.md": (
        "Step 3: project-local Stata packages (ado folder), R renv, Python environments; custom software.",
        ["preparing-replication-package-step3", "faq/custom-software-access", "faq/r-stata-packages"]),
    "displays.md": (
        "Step 4: write every table and figure to files; empty or dynamically created output folder; authors' versions kept separately.",
        ["preparing-replication-package-step4"]),
    "testing.md": (
        "Step 5: testing on SIVACOR or in Docker, fallback testing, and submitting the tested package.",
        ["preparing-replication-package-step5", "preparing-replication-package-step5-docker", "preparing-replication-package-submit"]),
    "restricted-data.md": (
        "Data that cannot be provided (confidential, licensed, very large): README requirements on access, preservation, support for replication checks, codebooks; sharing privately with the Data Editor; PSID.",
        ["prepare-data-not-provided", "sharing-restricted-data", "faq/confidential-data-provide", "faq/confidential-data-metadata", "faq/psid-data-remove"]),
    "separate-deposits.md": (
        "Separate data deposits (different license, independent value), restricted deposits at ICPSR, DataLumos.",
        ["creating-separate-data-deposit", "creating-restricted-data-deposit-icpsr", "creating-datalumos-deposit"]),
    "licensing.md": (
        "Choosing licenses for data and code, the LICENSE template, reuse of published data.",
        ["Licensing_guidance", "LICENSE-template", "faq/reuse-data-licensing"]),
    "deposit-openicpsr.md": (
        "Depositing at the AEA Data and Code Repository (openICPSR): metadata, upload, submitting, citing, changing a deposit.",
        ["data-deposit-aea", "deposit-aea-metadata", "deposit-aea-upload", "deposit-aea-submit", "sharing-openicpsr",
         "faq/modify-repository-locked", "faq/update-published-repository", "faq/rct-registry-alignment"]),
    "deposit-other-repositories.md": (
        "Display guidelines for other trusted repositories (Zenodo, Dataverse, Code Ocean, ...), publishing and updating there.",
        ["guidelines-other-repositories", "other-repos-metadata", "other-repos-specific", "other-repos-publishing",
         "using_codeocean", "faq/version-control-integration"]),
    "pandp.md": (
        "Requirements for AEA Papers and Proceedings replication packages.",
        ["preparing-for-pandp"]),
    "manuscript.md": (
        "What the manuscript must contain (data citations, citation of the package, ethics/IRB footnote), submitting, and revisions after the Data Editor's report.",
        ["step-3", "prepare-ethics", "submit-revisions"]),
    "after-submission.md": (
        "What happens after submission, how reproducibility checks work, and what the outcomes mean.",
        ["next", "reproducibility-checks"]),
}

# Sections addressed to website readers about using an AI assistant: the
# agent reading the skill does not need them.
SKIP_SECTIONS = {"Using an AI assistant"}

# The template README is bundled (not generated from the site): a pinned copy
# of template-README.md from https://github.com/social-science-data-editors/template_README
# lives in scripts/vendor/. To update it, replace that file and TEMPLATE_COMMIT.
TEMPLATE_REF = "template-readme.md"
TEMPLATE_COMMIT = "d19e7b16daa2bb60bb14bc525a442c97163151ba"
TEMPLATE_SRC = WEBSITE / "scripts" / "vendor" / "template-README.md"

PAGE_TO_REF = {page: ref for ref, (_, pages) in REFERENCES.items() for page in pages}


def agent_checks(front):
    """The optional agent-checks: list in a page's front matter."""
    m = re.search(r"^agent-checks:\s*\n((?:\s+-\s.*\n?)+)", front, re.M)
    if not m:
        return []
    return [re.sub(r"^\s+-\s+", "", ln).strip().strip('"') for ln in m.group(1).splitlines() if ln.strip()]


def page_title(front):
    m = re.search(r"^title:\s*(.*)$", front, re.M)
    return m.group(1).strip().strip('"').strip("'") if m else ""


def convert_link(target, current_ref):
    """Map a site-internal link target to a reference file or a site URL."""
    if re.match(r"^[a-z]+:", target) or target.startswith("#"):
        return target
    path, _, anchor = target.partition("#")
    page = re.sub(r"\.(qmd|html)$", "", path.lstrip("/"))
    if page.startswith("images/") or "." in Path(page).name:
        return SITE + path.lstrip("/")
    frag = f"#{anchor}" if anchor else ""
    ref = PAGE_TO_REF.get(page)
    if ref:
        return ref + frag if ref != current_ref else frag or "#"
    return SITE + page + ".html" + frag


def qmd_to_md(text, current_ref):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    front, body = (m.group(1), text[m.end():]) if m else ("", text)
    out, fence, raw, skip = [], False, False, 0
    for ln in body.split("\n"):
        s = ln.strip()
        hm0 = None if fence else re.match(r"^(#{1,6}) (.*)$", ln)
        if skip and hm0 and len(hm0.group(1)) <= skip:
            skip = 0
        if hm0 and hm0.group(2).strip() in SKIP_SECTIONS:
            skip = len(hm0.group(1))
        if skip:
            continue
        inc = re.match(r"^\{\{<\s*include\s+(\S+)\s*>\}\}$", s)
        if inc:
            out.append("```text\n" + (WEBSITE / inc.group(1)).read_text(encoding="utf-8").rstrip() + "\n```")
            continue
        if s.startswith("```{=html}"):
            raw = True
            continue
        if raw:
            if s.startswith("```"):
                raw = False
            continue
        if s.startswith("```"):
            fence = not fence
            out.append(ln)
            continue
        if fence:
            out.append(ln)
            continue
        if re.match(r"^\[◀|^\[!\[Next", s) or s.startswith("<div style=\"page-break"):
            continue
        cm = re.match(r"^:{3,}\s*\{.*?title=\"([^\"]*)\".*\}\s*$", s)
        if cm:
            out.append(f"**{cm.group(1)}**\n")
            continue
        if re.match(r"^:{3,}", s):
            continue
        # headings: drop Quarto attributes, keeping an explicit id as an anchor
        hm = re.match(r"^(#{1,6} .*?)\s*\{([^}]*)\}\s*$", ln)
        if hm:
            idm = re.search(r"#([\w\-.]+)", hm.group(2))
            if idm:
                out.append(f'<a id="{idm.group(1)}"></a>\n')
            ln = hm.group(1)
        # linked images -> plain links; other images dropped
        ln = re.sub(r"\[!\[([^\]]*)\]\([^)]*\)(\{[^}]*\})?\]\(([^)]*)\)", r"[\1](\3)", ln)
        ln = re.sub(r"!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?", "", ln)
        # spans/attributes left on links
        ln = re.sub(r"(\]\([^)]*\))\{[^}]*\}", r"\1", ln)
        ln = re.sub(r"\]\(([^)\s]+)\)", lambda mm: "](" + convert_link(mm.group(1), current_ref) + ")", ln)
        ln = re.sub(r"\[([^\]]*)\]\(#\)", r"\1", ln)
        out.append(ln)
    md = "\n".join(out)
    md = re.sub(r"\n{3,}", "\n\n", md).strip()
    return page_title(front), md, agent_checks(front)


def build_references():
    files = {}
    for ref, (desc, pages) in REFERENCES.items():
        parts = [f"<!-- Generated by website/scripts/build_agent_skill.py from the AEA Data Editor guidance; do not edit. -->\n",
                 f"# {Path(ref).stem.replace('-', ' ').capitalize()}\n", f"{desc}\n"]
        body, checks = [], []
        for page in pages:
            src = WEBSITE / f"{page}.qmd"
            title, md, page_checks = qmd_to_md(src.read_text(encoding="utf-8"), ref)
            checks += [f"{c} (source: <{SITE}{page}.html>)" for c in page_checks]
            # demote page headings by one level, so the page title is ##
            md = re.sub(r"^(#{1,5}) ", r"#\1 ", md, flags=re.M)
            body.append(f"\n## {title}\n\nSource: <{SITE}{page}.html>\n\n{md}\n")
        if checks:
            parts.append("## What to check\n\nThe details are in the sections below.\n\n" +
                         "\n".join(f"- {c}" for c in checks) + "\n")
        files[ref] = "\n".join(parts + body)
    files[TEMPLATE_REF] = (
        "<!-- Bundled by website/scripts/build_agent_skill.py; do not edit. -->\n\n"
        "# Template README for social science replication packages\n\n"
        "Bundled copy of the template README endorsed by the AEA, from "
        "<https://github.com/social-science-data-editors/template_README> "
        f"(commit {TEMPLATE_COMMIT[:7]}); rendered at "
        "<https://social-science-data-editors.github.io/template_README/>. "
        "Licensed under CC BY-NC 4.0 by its authors (Vilhuber, Koren, Llull, Connolly, Oswald, Morrow, and contributors). "
        "Lines starting with `> INSTRUCTIONS:` explain what each section must contain.\n\n"
        + re.sub(r"(?s)\A---\n.*?\n---\n", "", TEMPLATE_SRC.read_text(encoding="utf-8")).strip() + "\n")
    index = ["<!-- Generated by website/scripts/build_agent_skill.py; do not edit. -->\n",
             "# Reference files\n",
             f"Generated from the AEA Data Editor guidance at <{SITE}>. Load a file only when SKILL.md says it applies.\n",
             "| File | Contents | Source pages |", "|---|---|---|"]
    for ref, (desc, pages) in REFERENCES.items():
        index.append(f"| [{ref}]({ref}) | {desc} | {', '.join(pages)} |")
    index.append(f"| [{TEMPLATE_REF}]({TEMPLATE_REF}) | The template README (bundled, CC BY-NC 4.0): required README sections with instructions and examples. | template_README@{TEMPLATE_COMMIT[:7]} |")
    files["README.md"] = "\n".join(index) + "\n"
    return files


def check_skill_md():
    """Every references/*.md and checks/*.md that SKILL.md or a check module names must exist."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in [SKILL / "SKILL.md", *sorted((SKILL / "checks").glob("*.md"))])
    named = set(re.findall(r"references/([\w\-]+\.md)", text))
    missing = sorted(n for n in named if n not in REFERENCES and n not in ("README.md", TEMPLATE_REF))
    missing += sorted(f"checks/{n}" for n in set(re.findall(r"checks/([\w\-]+\.md)", text)) if not (SKILL / "checks" / n).exists())
    unused = sorted(r for r in REFERENCES if r not in named)
    if missing:
        sys.exit(f"SKILL.md or checks/ name files that do not exist: {missing}")
    if unused:
        print(f"note: reference files not named in SKILL.md or checks/: {unused}", file=sys.stderr)


def main():
    files = build_references()
    check_skill_md()
    if "--check" in sys.argv:
        stale = [n for n, c in files.items()
                 if not (REFS / n).exists() or (REFS / n).read_text(encoding="utf-8") != c]
        extra = [p.name for p in REFS.glob("*.md") if p.name not in files]
        if stale or extra:
            sys.exit(f"skill references are out of date (stale: {stale}, extra: {extra}); "
                     "run website/scripts/build_agent_skill.py and commit")
        print("skill references are up to date")
        return
    REFS.mkdir(parents=True, exist_ok=True)
    for p in REFS.glob("*.md"):
        if p.name not in files:
            p.unlink()
    for name, content in files.items():
        (REFS / name).write_text(content, encoding="utf-8")
    print(f"wrote {len(files)} files to {REFS.relative_to(WEBSITE.parent)}")

    out = os.environ.get("QUARTO_PROJECT_OUTPUT_DIR")
    if out:
        dest = WEBSITE / out / "agents" / SKILL_NAME      # an absolute `out` replaces WEBSITE
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(SKILL, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.make_archive(str(dest.parent / SKILL_NAME), "zip", root_dir=dest.parent, base_dir=SKILL_NAME)
        print(f"published skill to {dest} and {dest.parent / (SKILL_NAME + '.zip')}")


if __name__ == "__main__":
    main()
