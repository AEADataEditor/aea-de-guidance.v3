# Check: links to data and documentation

Dead links to data sources are a frequent finding. The survey counts the URLs and DOIs in the documentation (README, data availability statements in `.docx`/`.pdf`/`.md`/`.txt`) and the code. Checking them contacts each site, so **ask the author first**:

1. Show the list: `python scripts/survey.py <root> --list-links` (no network).
2. If they agree: `python scripts/survey.py <root> --check-links`. It uses only Python and installs nothing, and reports failed links (with the file that cites them), links that refuse automated checks (open those by hand), and links redirected to another site.
3. If the author prefers a dedicated link checker, use one already installed (check with `command -v`, or `where` on Windows): `lychee` (`lychee --no-progress README.md`), `markdown-link-check` (Node.js, Markdown only; `npx markdown-link-check README.md`), or `linkchecker` (Python 3.10+, for HTML). Install one only with the author's permission, and only for the user, not system-wide: `winget install --id lycheeverse.lychee`, `scoop install lychee`, `brew install lychee`, `cargo install lychee`, or `pipx install linkchecker`.

Also check that each data location is a trusted repository or the provider's archive (see `checks/restricted-data.md`). If the author declines, report "links: not checked, author declined".
