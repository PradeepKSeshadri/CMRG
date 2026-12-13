#!/usr/bin/env python3
"""Build the gallery's permanent item pages and QR codes from gallery.json.

For every item in gallery.json this writes
    g/<id>/index.html   the page a printed QR code opens
    qr/<id>.svg         the QR code for that page (vector, for print)
and qr/sheet.html, a printable sheet of every QR code with its title.

QR codes point at  <site>/g/<id>/  (site = gallery.json "site").
Printed codes cannot be changed, so ids are permanent: every id ever built
is recorded in tools/gallery_ids.lock, and the build stops if one of them
is missing from gallery.json. To retire a result, keep its id and give it
new content.

Usage:  tools/.venv/bin/python tools/build_gallery.py
Needs:  segno  (pip install -r tools/requirements.txt)
"""
import html
import json
import re
import sys
from pathlib import Path

import segno

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "tools" / "gallery_ids.lock"
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TYPES = {"video", "image", "poster"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
NAVY = "#012149"

GTAG = """<script async src="https://www.googletagmanager.com/gtag/js?id=G-VGCK9VFN9Y"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-VGCK9VFN9Y');</script>"""

ITEM_CSS = """
@font-face{font-family:"League Spartan";src:url("../../images/brand/LeagueSpartan-Light.ttf") format("truetype");font-weight:300;font-display:swap}
:root{--navy:#012149;--gold:#facc15;--ink:#0f1729;--muted:#5a6b83;--line:#e6ebf2;--soft:#f6f8fb}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--ink);background:var(--soft)}
a{color:var(--navy)}
.top{background:var(--navy);color:#fff;display:flex;align-items:center;gap:14px;padding:10px 20px}
.top a{color:#fff;text-decoration:none;display:flex;align-items:center;gap:12px}
.top img{width:38px;height:38px;background:#fff;border-radius:8px;padding:3px}
.top .w{font-family:"League Spartan",system-ui,sans-serif;font-size:1.05rem;line-height:1.15}
.top .w small{display:block;opacity:.75;font-size:.78rem}
.top .back{margin-left:auto;border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:6px 14px;font-size:.9rem}
.top .back:hover{background:rgba(255,255,255,.1)}
main{max-width:1040px;margin:0 auto;padding:24px 18px 48px}
.stage{background:#0b1220;border-radius:14px;overflow:hidden;display:flex;justify-content:center}
.stage video,.stage img{display:block;width:100%;max-height:72vh;object-fit:contain;background:#0b1220}
.stage.poster{background:#fff;border:1px solid var(--line)}
.meta{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 6px}
.chip{font-size:.78rem;letter-spacing:.02em;border-radius:999px;padding:4px 10px;background:#fff;border:1px solid var(--line);color:var(--muted)}
.chip.c{background:var(--navy);color:#fff;border-color:var(--navy)}
.chip.s{border-color:var(--gold);color:var(--ink);background:#fffbea}
h1{font-family:"League Spartan",system-ui,sans-serif;font-weight:300;font-size:clamp(1.7rem,3.6vw,2.5rem);line-height:1.15;margin:8px 0 12px;color:var(--navy)}
p.lead{font-size:1.12rem;line-height:1.6;margin:0 0 14px}
.hard{border-left:4px solid var(--gold);background:#fff;padding:12px 16px;border-radius:0 10px 10px 0;line-height:1.55}
.hard b{display:block;font-size:.78rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
.credit{color:var(--muted);font-size:.95rem;margin-top:14px}
.links{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
.links a{background:var(--navy);color:#fff;text-decoration:none;border-radius:8px;padding:8px 14px;font-size:.92rem}
nav.pn{display:flex;justify-content:space-between;gap:12px;margin-top:34px;border-top:1px solid var(--line);padding-top:18px}
nav.pn a{text-decoration:none;max-width:48%;font-size:.95rem}
nav.pn a small{display:block;color:var(--muted);font-size:.78rem}
footer{text-align:center;color:var(--muted);font-size:.85rem;padding:20px}
"""


def fail(msg):
    sys.exit(f"build_gallery: {msg}")


def month_label(ym):
    y, m = ym.split("-")
    return f"{MONTHS[int(m) - 1]} {y}"


def esc(s):
    return html.escape(s or "", quote=True)


def check(data):
    seen = set()
    cols = {c["id"] for c in data["collections"]}
    for it in data["items"]:
        i = it.get("id", "")
        if not ID_RE.match(i):
            fail(f"bad id {i!r}: use lower-case words joined by hyphens")
        if i in seen:
            fail(f"duplicate id {i!r}")
        seen.add(i)
        if it.get("type") not in TYPES:
            fail(f"{i}: type must be one of {sorted(TYPES)}")
        if it.get("collection") not in cols:
            fail(f"{i}: unknown collection {it.get('collection')!r}")
        if not re.match(r"^\d{4}-\d{2}$", it.get("date", "")):
            fail(f"{i}: date must be YYYY-MM")
        for k in ("media", "poster"):
            if it.get(k) and not (ROOT / it[k]).is_file():
                fail(f"{i}: {k} file {it[k]} not found")
    locked = set(LOCK.read_text().split()) if LOCK.exists() else set()
    missing = sorted(locked - seen)
    if missing:
        fail("these ids were built before and may be printed as QR codes; "
             "they must stay in gallery.json: " + ", ".join(missing))
    return seen | locked


def ordered(items):
    # newest first; JSON order breaks ties
    return sorted(items, key=lambda it: it["date"], reverse=True)


def media_html(it):
    up = "../../"
    if it["media"].endswith(".mp4"):
        poster = f' poster="{up}{esc(it["poster"])}"' if it.get("poster") else ""
        # short clips loop on their own, muted; an item with "loop": false
        # (a long video such as the showreel) waits for a tap
        flags = ("autoplay muted loop playsinline controls" if it.get("loop", True)
                 else 'controls playsinline preload="metadata"')
        return (f'<div class="stage"><video {flags}{poster} aria-label="{esc(it["title"])}">'
                f'<source src="{up}{esc(it["media"])}" type="video/mp4"></video></div>')
    cls = "stage poster" if it["type"] == "poster" else "stage"
    return (f'<div class="{cls}"><a href="{up}{esc(it["media"])}">'
            f'<img src="{up}{esc(it["media"])}" alt="{esc(it["title"])}"></a></div>')


def item_page(it, col_label, prev, nxt, site):
    chips = [f'<span class="chip c">{esc(col_label)}</span>',
             f'<span class="chip">{month_label(it["date"])}</span>']
    chips += [f'<span class="chip s">{esc(s)}</span>' for s in it.get("software", [])]
    hard = (f'<div class="hard"><b>What makes it hard</b>{esc(it["hard"])}</div>'
            if it.get("hard") else "")
    credit = f'<p class="credit">{esc(it["credit"])}</p>' if it.get("credit") else ""
    links = "".join(f'<a href="{esc(l["href"])}">{esc(l["label"])}</a>' for l in it.get("links", []))
    links = f'<div class="links">{links}</div>' if links else ""
    pn = ""
    if prev or nxt:
        a = (f'<a href="../{prev["id"]}/"><small>&larr; Previous</small>{esc(prev["title"])}</a>'
             if prev else "<span></span>")
        b = (f'<a href="../{nxt["id"]}/" style="text-align:right"><small>Next &rarr;</small>{esc(nxt["title"])}</a>'
             if nxt else "<span></span>")
        pn = f'<nav class="pn">{a}{b}</nav>'
    url = f'{site}/g/{it["id"]}/'
    desc = it.get("caption") or it["title"]
    og_img = it.get("poster") or (it["media"] if not it["media"].endswith(".mp4") else "")
    og = f'<meta property="og:image" content="{site}/{esc(og_img)}">' if og_img else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{GTAG}
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(it["title"])} | CMRG Gallery</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(it["title"])}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
{og}
<link rel="canonical" href="{url}">
<link rel="icon" type="image/png" href="../../images/brand/CMRG-Icon.png">
<style>{ITEM_CSS}</style>
</head>
<body>
<header class="top">
  <a href="../../index.html"><img src="../../images/brand/CMRG-Icon.png" alt="CMRG symbol">
    <span class="w">Computational Multiphysics Research Group<small>IIT Madras</small></span></a>
  <a class="back" href="../../gallery.html?c={it["collection"]}">All of {esc(col_label)}</a>
</header>
<main>
{media_html(it)}
<div class="meta">{"".join(chips)}</div>
<h1>{esc(it["title"])}</h1>
{f'<p class="lead">{esc(it["caption"])}</p>' if it.get("caption") else ""}
{hard}
{credit}
{links}
{pn}
</main>
<footer>Computational Multiphysics Research Group &middot; Department of Aerospace Engineering &middot; IIT Madras &middot; <a href="../../gallery.html">Gallery</a></footer>
</body>
</html>
"""


def qr_sheet(items, cols, site):
    cards = []
    for it in items:
        cards.append(
            f'<div class="q"><img src="{it["id"]}.svg" alt="QR code">'
            f'<div class="t">{esc(it["title"])}</div>'
            f'<div class="u">{esc(site.split("://", 1)[1])}/g/{it["id"]}/</div>'
            f'<div class="c">{esc(cols[it["collection"]])}</div></div>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>CMRG gallery QR codes</title>
<style>
@page{{size:A4;margin:12mm}}
body{{font-family:system-ui,Arial,sans-serif;color:#0f1729;margin:0}}
h1{{font-size:14pt;color:{NAVY};margin:0 0 4mm}}
p{{font-size:9pt;color:#5a6b83;margin:0 0 6mm}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:6mm}}
.q{{border:0.3mm dashed #c7cfdb;border-radius:3mm;padding:4mm;text-align:center;break-inside:avoid}}
.q img{{width:38mm;height:38mm}}
.t{{font-size:9.5pt;font-weight:600;margin-top:2mm;line-height:1.25}}
.u{{font-size:7pt;color:#5a6b83;margin-top:1mm;word-break:break-all}}
.c{{font-size:7pt;color:{NAVY};margin-top:1mm;text-transform:uppercase;letter-spacing:.06em}}
</style></head><body>
<h1>CMRG gallery: QR codes</h1>
<p>Each code opens the item's permanent page. Print at 100 % scale; keep codes at least 2 cm wide.</p>
<div class="grid">{"".join(cards)}</div>
</body></html>
"""


def main():
    data = json.loads((ROOT / "gallery.json").read_text())
    site = data["site"].rstrip("/")
    all_ids = check(data)
    cols = {c["id"]: c["label"] for c in data["collections"]}
    items = ordered(data["items"])

    gdir, qdir = ROOT / "g", ROOT / "qr"
    gdir.mkdir(exist_ok=True)
    qdir.mkdir(exist_ok=True)

    for c in cols:
        group = [it for it in items if it["collection"] == c]
        for k, it in enumerate(group):
            prev = group[k - 1] if k > 0 else None
            nxt = group[k + 1] if k + 1 < len(group) else None
            d = gdir / it["id"]
            d.mkdir(exist_ok=True)
            (d / "index.html").write_text(item_page(it, cols[c], prev, nxt, site))
            segno.make(f'{site}/g/{it["id"]}/', error="m").save(
                qdir / f'{it["id"]}.svg', scale=10, border=2, dark=NAVY)

    (qdir / "sheet.html").write_text(qr_sheet(items, cols, site))
    LOCK.write_text("\n".join(sorted(all_ids)) + "\n")

    stale = [p.name for p in gdir.iterdir() if p.is_dir() and p.name not in all_ids]
    print(f"built {len(items)} item pages and QR codes; sheet: qr/sheet.html")
    if stale:
        print("note: folders in g/ with no entry in gallery.json:", ", ".join(stale))


if __name__ == "__main__":
    main()
