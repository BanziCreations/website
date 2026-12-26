#!/usr/bin/env python3
"""ILVETOtech site checks. Standard library only. Run from the repo root.
Errors fail the run; warnings are listed but do not fail it."""
import os, re, sys
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote

ROOT = os.getcwd()
SITE = "https://www.ilvetotech.com"
errors, warns = [], []
SKIP_DIRS = {".git", ".github", "node_modules"}
AFFILIATE_MARKERS = ("p6efkg",)   # parts of your Aura affiliate link; add more if you get new ones

def pages():
    for d, ds, fs in os.walk(ROOT):
        ds[:] = [x for x in ds if x not in SKIP_DIRS]
        for f in fs:
            if f.endswith(".html"):
                yield os.path.relpath(os.path.join(d, f), ROOT)

class P(HTMLParser):
    def __init__(s):
        super().__init__(); s.h1 = 0; s.title = ""; s.in_title = False
        s.meta = {}; s.canon = None; s.links = []; s.imgs = []; s.ids = set()
        s.aff_bad = []; s.noscript = 0
    def handle_starttag(s, t, a):
        a = dict(a)
        if "id" in a: s.ids.add(a["id"])
        if t == "h1": s.h1 += 1
        elif t == "title": s.in_title = True
        elif t == "meta" and a.get("name"): s.meta[a["name"].lower()] = a.get("content", "")
        elif t == "link" and a.get("rel") == "canonical": s.canon = a.get("href")
        elif t == "a" and a.get("href"):
            s.links.append(a["href"])
            if any(m in a["href"] for m in AFFILIATE_MARKERS) and "sponsored" not in (a.get("rel") or ""):
                s.aff_bad.append(a["href"])
        elif t == "img":
            if "facebook.com/tr" not in a.get("src", ""): s.imgs.append(a)
    def handle_endtag(s, t):
        if t == "title": s.in_title = False
    def handle_data(s, d):
        if s.in_title: s.title += d

def exists(page, ref):
    ref = unquote(ref.split("#")[0].split("?")[0])
    base = os.path.dirname(page)
    p = os.path.normpath(os.path.join(ROOT, ref.lstrip("/"))) if ref.startswith("/") else os.path.normpath(os.path.join(ROOT, base, ref))
    return os.path.exists(p) or os.path.exists(os.path.join(p, "index.html"))

parsed = {}
for pg in sorted(pages()):
    p = P(); p.feed(open(pg, encoding="utf8").read()); parsed[pg] = p

sm = open("sitemap.xml", encoding="utf8").read() if os.path.exists("sitemap.xml") else ""
sm_urls = set(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm))

for pg, p in parsed.items():
    if pg == "thank-you.html": noindex = True
    else: noindex = "noindex" in p.meta.get("robots", "")
    t = p.title.strip(); d = p.meta.get("description", "").strip()
    if p.h1 == 0 and "product-page.js" in open(pg, encoding="utf8").read():
        warns.append(f"{pg}: the H1 is added by JavaScript only; a static H1 in the HTML is safer for search")
    elif p.h1 != 1: errors.append(f"{pg}: has {p.h1} H1 tags (needs exactly 1)")
    if not t: errors.append(f"{pg}: missing <title>")
    elif len(t) > 65: warns.append(f"{pg}: title is {len(t)} characters (aim for 65 or fewer)")
    if not noindex:
        if not d: errors.append(f"{pg}: missing meta description")
        elif not 70 <= len(d) <= 165: warns.append(f"{pg}: description is {len(d)} characters (aim for 70 to 165)")
        if not p.canon: errors.append(f"{pg}: missing canonical link")
        url = SITE + "/" + pg if pg != "index.html" else SITE + "/"
        alt = SITE + "/" + pg
        if not ({url, alt, url.removesuffix("index.html")} & sm_urls) and pg != "index.html":
            warns.append(f"{pg}: not found in sitemap.xml")
        if "viewport" not in p.meta: errors.append(f"{pg}: missing viewport meta tag")
    for im in p.imgs:
        if "alt" not in im: errors.append(f"{pg}: image without alt attribute: {im.get('src')}")
        elif not im["alt"].strip(): warns.append(f"{pg}: empty alt text: {im.get('src')}")
        src = im.get("src", "")
        if src and not src.startswith(("http", "data:")) and not exists(pg, src):
            errors.append(f"{pg}: missing image file {src}")
    for href in p.links:
        if href.startswith(("http", "mailto:", "tel:", "javascript:")): continue
        if href.startswith("#"):
            if href != "#" and href[1:] not in p.ids: errors.append(f"{pg}: broken anchor {href}")
        elif not exists(pg, href): errors.append(f"{pg}: broken link {href}")
        elif "#" in href:
            tgt = href.split("#")[0]
            tp = os.path.normpath(os.path.join(os.path.dirname(pg), unquote(tgt))) if tgt else pg
            if tp in parsed and href.split("#")[1] not in parsed[tp].ids:
                warns.append(f"{pg}: anchor not found on target: {href}")
    for h in p.aff_bad:
        errors.append(f"{pg}: Aura link without rel=\"sponsored\": {h}")
    for m in re.finditer(r"banzihugh|@gmail\.com", open(pg, encoding="utf8").read()):
        errors.append(f"{pg}: personal email address found in page"); break

for u in sm_urls:
    path = u.replace(SITE, "").lstrip("/") or "index.html"
    if path.endswith("/"): path += "index.html"
    if not os.path.exists(path): errors.append(f"sitemap.xml lists a page that does not exist: {u}")

for d, ds, fs in os.walk("assets"):
    for f in fs:
        fp = os.path.join(d, f); sz = os.path.getsize(fp)
        if f.lower().endswith((".jpg", ".jpeg", ".png")) and sz > 300_000:
            warns.append(f"{fp}: image is {sz//1000} KB (aim for under 300 KB; consider WebP)")
        if f.lower().endswith((".mp4", ".mov")) and sz > 1_000_000:
            warns.append(f"{fp}: video is {sz//1000} KB")

print(f"Checked {len(parsed)} pages.")
for w in warns: print("WARNING:", w)
for e in errors: print("ERROR:  ", e)
print(f"\n{len(errors)} error(s), {len(warns)} warning(s).")
sys.exit(1 if errors else 0)
