#!/usr/bin/env python3
"""Build the static Keys site from the synced notes in ./content.

Reads the notes (Quartz Syncer puts the published ones into ./content),
renders them with the templates below and writes plain HTML into ./public
(the directory Cloudflare Pages serves). No framework, no JavaScript
except an optional light/dark toggle.

    python3 build.py            # build into ./public
    python3 -m http.server -d public 8000
"""
import html
import re
import shutil
from pathlib import Path

import markdown
import yaml

HERE = Path(__file__).parent
VAULT = HERE / "content"
OUT = HERE / "public"

SITE = "Christian Schmidt"
BASE = "https://cschmidt.science"
CREDITS = "Strategic Initiatives Coordinator · Kula: Library Futures Academy · University of Victoria Libraries · Victoria, BC"
SOCIAL = [
    ("LinkedIn", "https://www.linkedin.com/in/librarianshipahoi/"),
    ("Mastodon", "https://openbiblio.social/@Dieter_Boolean"),
    ("ORCiD", "https://orcid.org/0000-0001-9116-223X"),
]

# note file, output file, nav label, title lines, bar heights (percent), kind
PAGES = [
    ("My Work", "my-work.html", "my work", ["my", "work"], [55, 90, 40, 75, 60], "sections"),
    ("Degrees & Positions Held", "degrees-positions.html", "degrees", ["degrees", "& positions"], [80, 45, 65, 100, 50, 70], "sections"),
    ("Publications", "publications.html", "publications", ["publications"], [60, 100, 45, 80, 35, 70], "tiles"),
    ("Presentations", "presentations.html", "presentations", ["presentations"], [95, 50, 70, 40, 85], "tiles"),
    ("Blog Posts & Public Writing", "blog-writing.html", "writing", ["blog", "& writing"], [45, 75, 100, 55, 65, 85], "tiles"),
    ("Teaching", "teaching.html", "teaching", ["teaching"], [70, 100, 50, 85, 40], "sections"),
    ("Mentorship", "mentorship.html", "mentorship", ["mentorship"], [100, 60, 80, 45, 70], "sections"),
    ("Service", "service.html", "service", ["service &", "memberships"], [50, 85, 65, 100, 40, 75], "sections"),
    ("Contact", "contact.html", "contact", ["contact"], [65, 100, 45, 80, 55], "contact"),
]
HOME_BARS = [46, 72, 100, "photo", 62, 84, 38]
IMAGES = {
    "Pasted image 20260304175836.png": "img/portrait.jpg",
    "Pasted image 20260304205815.png": "img/grandfather.jpg",
    "20250504_153334.jpg": "img/festival.jpg",
}

MD = markdown.Markdown(extensions=["extra", "smarty"], output_format="html")


# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(s, quote=True)


def slug(text):
    """Heading anchor, same scheme the old site used (keeps '--' for '&')."""
    s = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"\s", "-", s.strip())


def fix_links(h):
    h = re.sub(r'href="/My-Work(#[^"]*)?"', lambda m: f'href="my-work.html{m.group(1) or ""}"', h)
    h = h.replace('href="Service"', 'href="service.html"')
    return h


def render(text):
    """Markdown to HTML (block level)."""
    text = re.sub(r"\]\(\[[^\]]*\]\((https?://[^)]+)\)\)", r"](\1)", text)  # malformed nested link
    text = re.sub(r"([^\n-][^\n]*)\n(- )", r"\1\n\n\2", text)  # list needs a blank line before it
    MD.reset()
    return fix_links(MD.convert(text.strip()))


def inline(text):
    h = render(text).strip()
    return re.sub(r"^<p>(.*)</p>$", r"\1", h, flags=re.S)


def load(name):
    raw = (VAULT / f"{name}.md").read_text(encoding="utf-8")
    raw = re.sub(r"(?m)^((?:>\s*)?)_(.+)_[ \t]*$", r"\1*\2*", raw)  # Quartz Syncer writes _x_, the parser expects *x*
    raw = re.sub(r"\]\(\[[^\]]*\]\\?\((https?://[^)\\]+)\\?\)\)", r"](\1)", raw)  # malformed nested link (Syncer escapes its parens)
    raw = raw.replace("\\&", "&")  # Syncer escapes & inside URLs
    m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
    meta = yaml.safe_load(m.group(1)) or {}
    return meta, m.group(2)


def parse_blocks(body):
    """-> list of ('h2', text) | ('p', text) | ('callout', type, title, body)."""
    blocks, para, lines = [], [], body.split("\n")
    i = 0

    def flush():
        if para:
            blocks.append(("p", "\n".join(para).strip()))
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("## "):
            flush(); blocks.append(("h2", ln[3:].strip()))
        elif ln.strip() == "---":
            flush()
        elif re.match(r">\s*\[!(\w+)\]", ln):
            flush()
            mm = re.match(r">\s*\[!(\w+)\]\s*(.*)", ln)
            ctype, title = mm.group(1), mm.group(2).strip()
            cb = []
            i += 1
            while i < len(lines) and lines[i].startswith(">"):
                cb.append(re.sub(r"^>\s?", "", lines[i]).rstrip())
                i += 1
            blocks.append(("callout", ctype, title, "\n".join(cb).strip()))
            continue
        elif ln.strip() == "":
            flush()
        else:
            para.append(ln)
        i += 1
    flush()
    return blocks


# ---------------------------------------------------------------- components
def bars(heights, photo=None):
    out = ['<div class="bars" aria-hidden="true">']
    for h in heights:
        if h == "photo":
            out.append(f'<figure style="--h:100%"><img src="{photo[0]}" alt="" width="533" height="667"></figure>')
        else:
            out.append(f'<i style="--h:{h}%"></i>')
    out.append("</div>")
    return "".join(out)


def display(lines, cls="display-l"):
    spans = "".join(f'<span style="--i:{n}">{esc(t)}</span>' for n, t in enumerate(lines))
    return f'<h1 class="display {cls}">{spans}</h1>'


def header(current):
    items = ""
    for _, out, label, *_ in PAGES:
        cur = ' aria-current="page"' if out == current else ""
        items += f'<li><a href="{out}"{cur}>{esc(label)}</a></li>'

    return f"""<header class="site-header"><div class="wrap">
<a class="wordmark" href="index.html">christian schmidt</a>
<nav class="nav" aria-label="Main"><ul>{items}<li><button type="button" id="theme-toggle" hidden></button></li></ul></nav>
</div></header>"""


def footer():
    links = "".join(f'<li><a href="{u}" rel="me">{esc(n)}</a></li>' for n, u in SOCIAL)
    return f"""<footer class="site-footer"><div class="wrap">
<p class="credits">© 2026 {SITE} · {esc(CREDITS.split(' · ', 1)[0])}, University of Victoria Libraries</p>
<ul>{links}</ul>
</div></footer>"""


HEAD_SCRIPT = "<script>try{var t=localStorage.getItem('theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>"
TOGGLE_SCRIPT = """<script>
(function(){var b=document.getElementById('theme-toggle');if(!b)return;var r=document.documentElement;
function cur(){return r.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}
function label(){b.textContent=cur()==='dark'?'light':'dark'}
b.hidden=false;label();
b.addEventListener('click',function(){var n=cur()==='dark'?'light':'dark';r.setAttribute('data-theme',n);try{localStorage.setItem('theme',n)}catch(e){}label()})})();
</script>"""


def page(title, desc, current, body):
    full = SITE if title == SITE else f"{title} | {SITE}"
    url = BASE + "/" + ("" if current == "index.html" else current.removesuffix(".html"))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="preload" href="fonts/jizDREVItHgc8qDIbSTKq4XkRiUf2zc.woff2" as="font" type="font/woff2" crossorigin>
<link rel="canonical" href="{url}">
<link rel="icon" href="favicon.ico">
<meta property="og:site_name" content="{esc(SITE)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(full)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="style.css">
{HEAD_SCRIPT}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{header(current)}
<main id="main">
{body}
</main>
{footer()}
{TOGGLE_SCRIPT}
</body>
</html>
"""


def page_head(lines, heights, stand):
    return f"""<section class="page-head" style="border:0"><div class="wrap"><div class="page-head-grid">
{bars(heights)}
<div>{display(lines)}<p class="stand" style="--n:{max(len(lines) - 1, 0)}">{esc(stand)}</p></div>
</div></div></section>"""


# ---------------------------------------------------------------- callouts
def cv_row(title, body):
    paras = body.split("\n\n", 1)
    when, rest = "", body
    mm = re.match(r"^\*(.+)\*$", paras[0].strip())
    if mm:
        when = mm.group(1)
        rest = paras[1] if len(paras) > 1 else ""
    what = render(rest) if rest.strip() else ""
    return f"""<div class="row"><div class="when">{esc(when)}</div><div class="what"><h3>{inline(title)}</h3>{what}</div></div>"""


def tile(title, body, theme, first):
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    cite = next((p for p in paras if not p.startswith("*(") and not p.startswith("→")), "")
    note = next((p for p in paras if p.startswith("*(")), "")
    more = next((p for p in paras if p.startswith("→")), "")
    year = (re.search(r"\((\d{4})\)", body) or [None, ""])[1]
    url = (re.search(r"\]\((https?://[^)\s]+)", cite) or [None, None])[1]
    if cite.startswith(f"({year})"):  # year already in the meta line (blog entries)
        cite = re.sub(r"^\(\d{4}\)\.?\s*", "", cite)
    meta = " · ".join(x for x in (year, theme) if x)
    h3 = f'<h3><a href="{esc(url)}">{esc(title)}</a></h3>' if url else f"<h3>{esc(title)}</h3>"
    out = [f'<article class="tile{" is-first" if first else ""}">']
    if meta:
        out.append(f'<p class="meta">{esc(meta)}</p>')
    out.append(h3)
    if cite:
        out.append(f'<div class="cite">{inline(cite)}</div>')
    if note:
        out.append(f'<p class="note">{inline(note.strip("*"))}</p>')
    if more:
        out.append(f'<p class="more">See also: {inline(more.lstrip("→ "))}</p>')
    out.append("</article>")
    return "".join(out), int(year) if year else 0


# ---------------------------------------------------------------- page kinds
def build_sections(blocks, first_heading=None):
    """Heading + content groups; rows for cv callouts, prose otherwise."""
    groups, cur = [], {"h": None, "items": []}
    for b in blocks:
        if b[0] == "h2":
            if cur["h"] is not None or cur["items"]:
                groups.append(cur)
            cur = {"h": b[1], "items": []}
        else:
            cur["items"].append(b)
    groups.append(cur)
    if first_heading and groups[0]["h"] is None:
        groups[0]["h"] = first_heading
    out = []
    for g in groups:
        content, row_buf = [], []

        def flush_rows():
            if row_buf:
                content.append(f'<div class="rows">{"".join(row_buf)}</div>')
                row_buf.clear()

        for it in g["items"]:
            if it[0] == "callout":
                row_buf.append(cv_row(it[2], it[3]))
            else:
                flush_rows()
                content.append(f'<div class="prose">{render(it[1])}</div>')
        flush_rows()
        hid = f' id="{slug(g["h"])}"' if g["h"] else ""
        h2 = f"<h2>{esc(g['h'])}</h2>" if g["h"] else "<div></div>"
        out.append(f'<section class="sect"{hid}>{h2}<div>{"".join(content)}</div></section>')
    return "\n".join(out)


def build_tiles(blocks):
    theme, items = None, []
    for b in blocks:
        if b[0] == "h2":
            theme = b[1]
        elif b[0] == "callout":
            items.append((b[2], b[3], theme))
    built = [tile(t, bd, th, False) for t, bd, th in items]
    order = sorted(range(len(built)), key=lambda i: -built[i][1])  # newest first, stable
    cards = []
    for rank, i in enumerate(order):
        cards.append(tile(items[i][0], items[i][1], items[i][2], rank == 0)[0])
    return f'<section class="sect is-wide"><div class="tiles">{"".join(cards)}</div></section>'


def build_contact(blocks):
    intro = next((b[1] for b in blocks if b[0] == "p" and not b[1].startswith("**")), "")
    rows = []
    for b in blocks:
        if b[0] == "p" and b[1].startswith("**"):
            for ln in b[1].split("\n"):
                mm = re.match(r"\*\*(.+?):\*\*\s*(.*)", ln.strip())
                if mm:
                    big = ' class="big"' if mm.group(1) == "Email" else ""
                    rows.append(f'<div class="row"><div class="when">{esc(mm.group(1))}</div><div class="what"><p{big}>{inline(mm.group(2))}</p></div></div>')
    return f"""<section class="sect"><div></div><div class="prose">{render(intro)}</div></section>
<section class="sect"><div></div><div class="contact rows">{"".join(rows)}</div></section>"""


# ---------------------------------------------------------------- home
def build_home():
    meta, body = load("index")
    blocks = re.split(r"^---\s*$", body, flags=re.M)
    stories = []
    for blk in blocks:
        mh = re.search(r"^## (.+)$", blk, re.M)
        if not mh:
            continue
        img = re.search(r'<img src="/([^"]+)" alt="([^"]*)"', blk)
        cap = re.search(r'<span class="caption">(.*?)</span>', blk, re.S)
        paras = re.findall(r"</div><p>(.*?)</p>|<p>(.*?)</p>", blk, re.S)
        ptxt = [a or b for a, b in paras]
        photo = ""
        if img:
            src = IMAGES.get(img.group(1), "")
            caption = f"<figcaption>{cap.group(1)}</figcaption>" if cap else ""
            photo = f'<figure class="photo"><img src="{src}" alt="{img.group(2)}" loading="lazy">{caption}</figure>'
        stories.append(f'<section class="story" id="{slug(mh.group(1))}"><div>{photo}</div><div><h2>{esc(mh.group(1))}</h2><div class="prose">{"".join(f"<p>{p}</p>" for p in ptxt)}</div></div></section>')

    hero = f"""<section class="hero"><div class="wrap">
<div class="hero-grid">
{bars(HOME_BARS, ["img/hero-bar.jpg"])}
<h1 class="display display-hero"><span style="--i:0">most</span><span style="--i:1">knowledge</span><span style="--i:2">should be</span><span style="--i:3">accessible</span><span style="--i:4">to all.</span></h1>
</div>
<p class="hero-name" aria-label="Christian Schmidt">Christian Schmidt</p>
<p class="credits">{esc(CREDITS)}</p>
</div></section>"""

    tiles = []
    for n, (note, out, label, lines, h, kind) in enumerate(PAGES):
        m, _ = load(note)
        tiles.append(
            f'<a class="tile nav-tile{" is-first" if n == 0 else ""}" href="{out}"><span class="num">{n + 1:02d}</span>'
            f'<h3>{esc(" ".join(lines))}</h3><p>{esc(m.get("description", ""))}</p></a>'
        )
    explore = f'<section class="sect is-wide"><h2>explore</h2><div class="tiles">{"".join(tiles)}</div></section>'
    desc = meta.get("description", "")
    return page(SITE, desc, "index.html", hero + '<div class="wrap">' + "".join(stories) + explore + "</div>")


# ---------------------------------------------------------------- extras
# Old Quartz URLs (slug of the note title) -> new pages.
REDIRECTS = {
    "/My-Work": "/my-work",
    "/Degrees--and--Positions-Held": "/degrees-positions",
    "/Publications": "/publications",
    "/Presentations": "/presentations",
    "/Blog-Posts--and--Public-Writing": "/blog-writing",
    "/Teaching": "/teaching",
    "/Mentorship": "/mentorship",
    "/Service": "/service",
    "/Contact": "/contact",
    "/index": "/",
    "/index.xml": "/",
    "/tags/*": "/",
}

NOT_FOUND = """<section class="page-head" style="border:0"><div class="wrap"><div class="page-head-grid">
{bars}
<div><h1 class="display display-l"><span style="--i:0">not</span><span style="--i:1">found</span></h1>
<p class="stand" style="--n:2">This page does not exist (any more). Try the <a href="index.html">home page</a> or one of the sections in the menu.</p></div>
</div></div></section>"""


def extras():
    """favicon, Open Graph image, inventory app, redirects, sitemap, robots, 404."""
    shutil.copy(HERE / "favicon.ico", OUT / "favicon.ico")
    for n in ("og-image.png",):
        shutil.copy(HERE / "quartz" / "static" / n, OUT / n)
    # the inventory app and its assets were served from /static/ by Quartz; keep those URLs alive
    shutil.copytree(HERE / "quartz" / "static", OUT / "static")
    (OUT / "_redirects").write_text("".join(f"{a} {b} 301\n" for a, b in REDIRECTS.items()), encoding="utf-8")
    urls = [BASE + "/"] + [f"{BASE}/{o.removesuffix('.html')}" for _, o, *_ in PAGES]
    sm = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n', encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    body = NOT_FOUND.format(bars=bars([60, 100, 40, 80, 55]))
    nf = page("Page not found", "This page does not exist.", "404.html", body)
    nf = re.sub(r'(href|src)="(?!https?:|#|/)', r'\1="/', nf)  # served at any depth, so absolute paths
    nf = nf.replace('<link rel="canonical" href="https://cschmidt.science/404">', '<meta name="robots" content="noindex">')
    (OUT / "404.html").write_text(nf, encoding="utf-8")


# ---------------------------------------------------------------- main
def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for f in ("style.css", "fonts", "img"):
        src = HERE / f
        shutil.copytree(src, OUT / f) if src.is_dir() else shutil.copy(src, OUT / f)
    (OUT / "index.html").write_text(build_home(), encoding="utf-8")
    for note, out, label, lines, h, kind in PAGES:
        meta, body = load(note)
        blocks = parse_blocks(body)
        if kind == "tiles":
            inner = build_tiles(blocks)
        elif kind == "contact":
            inner = build_contact(blocks)
        else:
            inner = build_sections(blocks, "committees" if note == "Service" else None)
        desc = meta.get("description", "")
        html_ = page_head(lines, h, desc) + '<div class="wrap">' + inner + "</div>"
        (OUT / out).write_text(page(meta.get("title", label), desc, out, html_), encoding="utf-8")
    extras()
    print("built", len(list(OUT.glob("*.html"))), "pages ->", OUT)


if __name__ == "__main__":
    main()
