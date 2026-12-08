# keys-site branch

Static Keys site (plain HTML + one CSS file), built by `build.py` from the notes in `content/` into `public/`. The Quartz files are still here so the branch stays mergeable with `v4`; they are not used by this build.

- Local build: `pip install -r requirements.txt && python3 build.py`, preview with `python3 -m http.server -d public 8000`.
- Cloudflare Pages build command (works for both `v4` and this branch):
  `if [ -f build.py ]; then pip install -r requirements.txt && python3 build.py; else npx quartz build; fi`
  Build output directory: `public` (unchanged).
- `build.py` copies `quartz/static/` to `public/static/` (inventory app keeps its URLs) and writes `_redirects`, `sitemap.xml`, `robots.txt`, `404.html`.
- Content flow is unchanged: Quartz Syncer writes the published notes into `content/`; `load()` in `build.py` normalizes Syncer's markdown quirks.
- Design rules: see the keys-site README / DESIGN.md.
