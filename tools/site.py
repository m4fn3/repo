#!/usr/bin/env python3
"""Checks and generated parts for the static site (Python 3 standard library only).

    python3 tools/site.py check            # validate every page; exit 1 on any error
    python3 tools/site.py build            # regenerate sitemap.xml, the Guides part of llms.txt,
                                           # the guide hub list, related-guide boxes and footer nav
    python3 tools/site.py new <slug> --title "..." --description "..."
                                           # new draft guide from guide/_template.html
    python3 tools/site.py rebase --from <old-base-url>
                                           # rewrite every absolute URL to BASE_URL (domain move)

All absolute URLs are derived from BASE_URL. Change it in ONE place (below), then run `rebase`.
Files and folders whose name starts with "_" or "." are not published by GitHub Pages (Jekyll)
and are skipped (guide/_template.html is a template, not a page).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

# ---------------------------------------------------------------------------
# The one constant. Everything absolute is derived from it.
BASE_URL = "https://m4fn3.github.io/repo/"
# Old bases that must no longer appear anywhere (fill in after a domain move, e.g. the github.io base).
LEGACY_BASES: tuple[str, ...] = ()
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
_base = urlsplit(BASE_URL)
ORIGIN = f"{_base.scheme}://{_base.netloc}"
OWNER_URL = ORIGIN + "/"                       # the author's home (Person.url)
PERSON_ID = ORIGIN + "/#person"                # Person @id used on every page
REPO_SOURCE_URL = BASE_URL.rstrip("/")         # what users type into Sileo/Zebra/Cydia
WEBSITE_ID = BASE_URL + "#website"
GUIDE_DIR = "guide"
TEMPLATE = ROOT / GUIDE_DIR / "_template.html"
STATE_FILE = ROOT / "tools" / "site-state.json"
SKIP_DIRS = {"debs", "tools", "node_modules"}

GA_ID = "G-49HWTGQECP"
GA_SNIPPET = """<!-- Google tag (GA4) -->
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-49HWTGQECP"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}
      gtag('js', new Date());
      gtag('config', 'G-49HWTGQECP');
      // Same-site link clicks (GA4 records links to other sites, such as Ko-fi, on its own)
      document.addEventListener('click', function (e) {
        var a = e.target.closest && e.target.closest('a[href]');
        if (!a || a.host !== location.host) return;
        gtag('event', 'internal_link_click', { link_url: a.href, link_text: (a.textContent || '').trim().slice(0, 100) });
      });
    </script>"""

ARTICLE_TYPES = {"Article", "TechArticle", "BlogPosting", "NewsArticle"}
LABELS = {  # UI words for generated parts, per page language
    "en": {"related": "Related guides", "home": "Home", "guides": "Guides"},
    "ja": {"related": "関連ガイド", "home": "ホーム", "guides": "ガイド"},
    "zh-Hans": {"related": "相关指南", "home": "首页", "guides": "指南"},
}
LANG_NAMES = {"en": "English", "ja": "日本語", "zh-Hans": "简体中文", "zh-Hant": "繁體中文"}
MARKER_RE = re.compile(r"<!-- ([\w:-]+):start -->.*?<!-- \1:end -->", re.S)
URL_RE = re.compile(r"https?://[^\s\"'<>)\]`]+")


def read_raw(path: Path) -> str:
    """Read without newline translation, so CRLF files stay CRLF."""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_raw(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


# --------------------------------------------------------------------------- parsing

class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.in_head = False
        self.titles: list[str] = []
        self.metas: list[dict] = []
        self.links: list[dict] = []
        self.ld_blocks: list[str] = []
        self.h1: list[str] = []
        self.refs: list[tuple[str, str]] = []   # (attr, value) for href/src/poster
        self.times: list[str] = []
        self.videos: list[dict] = []
        self.text_parts: list[str] = []
        self.classes: set[str] = set()
        self._stack: list[str] = []
        self._cur: str | None = None   # "title" | "ld" | "h1" | "skip"
        self._buf: list[str] = []
        self._video: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        for c in a.get("class", "").split():
            self.classes.add(c)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "head":
            self.in_head = True
        elif tag == "title":
            self._cur, self._buf = "title", []
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "script":
            self._cur = "ld" if a.get("type") == "application/ld+json" else "skip"
            self._buf = []
        elif tag == "style":
            self._cur = "skip"
        elif tag == "h1":
            self._cur, self._buf = "h1", []
        elif tag == "time" and a.get("datetime"):
            self.times.append(a["datetime"])
        elif tag == "video":
            self._video = {"attrs": a, "sources": []}
            self.videos.append(self._video)
        elif tag == "source" and self._video is not None:
            self._video["sources"].append(a.get("src", ""))
        for attr in ("href", "src", "poster"):
            if attr in a and tag not in ("link", "meta"):
                self.refs.append((attr, a[attr]))
        if tag == "link" and a.get("rel") in ("stylesheet", "icon"):
            self.refs.append(("href", a.get("href", "")))

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        elif tag == "title" and self._cur == "title":
            self.titles.append(ws("".join(self._buf)))
            self._cur = None
        elif tag == "script":
            if self._cur == "ld":
                self.ld_blocks.append("".join(self._buf))
            self._cur = None
        elif tag == "style":
            self._cur = None
        elif tag == "h1" and self._cur == "h1":
            self.h1.append(ws("".join(self._buf)))
            self._cur = None
        elif tag == "video":
            self._video = None

    def handle_data(self, data):
        if self._cur in ("title", "ld", "h1"):
            self._buf.append(data)
        if self._cur not in ("ld", "skip", "title"):
            self.text_parts.append(data)


class Page:
    def __init__(self, path: Path):
        self.path = path
        self.rel = path.relative_to(ROOT).as_posix()
        self.raw = read_raw(path)
        p = PageParser()
        p.feed(self.raw)
        self.p = p
        self.url = url_for(self.rel)
        self.text = ws(" ".join(p.text_parts))
        self.ld_errors: list[str] = []
        self.ld: list = []
        for i, block in enumerate(p.ld_blocks):
            try:
                self.ld.append(json.loads(block))
            except json.JSONDecodeError as e:
                self.ld_errors.append(f"JSON-LD block {i + 1} does not parse: {e}")

    def meta(self, key: str, attr: str = "name") -> list[str]:
        return [m.get("content", "") for m in self.p.metas if m.get(attr) == key]

    @property
    def noindex(self) -> bool:
        return any("noindex" in c.lower() for c in self.meta("robots"))

    @property
    def canonicals(self) -> list[str]:
        return [l.get("href", "") for l in self.p.links if l.get("rel") == "canonical"]

    @property
    def alternates(self) -> dict[str, str]:
        return {l["hreflang"]: l.get("href", "") for l in self.p.links
                if l.get("rel") == "alternate" and "hreflang" in l}

    @property
    def indexable(self) -> bool:
        return not self.noindex and self.canonicals == [self.url]

    def nodes(self) -> list[dict]:
        out = []
        for doc in self.ld:
            items = doc.get("@graph", [doc]) if isinstance(doc, dict) else doc
            out.extend(n for n in items if isinstance(n, dict))
        return out

    def nodes_of(self, *types: str) -> list[dict]:
        def typeset(n):
            t = n.get("@type", [])
            return set(t if isinstance(t, list) else [t])
        return [n for n in self.nodes() if typeset(n) & set(types)]

    @property
    def is_guide(self) -> bool:
        return self.rel.startswith(GUIDE_DIR + "/") and self.rel != f"{GUIDE_DIR}/index.html"

    @property
    def is_product(self) -> bool:
        return any(n.get("@id") == self.url + "#app" for n in self.nodes_of("SoftwareApplication"))

    @property
    def article(self) -> dict | None:
        arts = self.nodes_of(*ARTICLE_TYPES)
        return arts[0] if arts else None


def url_for(rel: str) -> str:
    if rel == "index.html":
        return BASE_URL
    if rel.endswith("/index.html"):
        return BASE_URL + rel[: -len("index.html")]
    return BASE_URL + rel


def local_for(url: str) -> Path | None:
    """Map a BASE_URL URL to the local file, or None if it is outside BASE_URL."""
    if not url.startswith(BASE_URL):
        return None
    rel = url[len(BASE_URL):].split("#")[0].split("?")[0]
    if rel == "" or rel.endswith("/"):
        rel += "index.html"
    return ROOT / rel


def published(rel_path: Path) -> bool:
    parts = rel_path.relative_to(ROOT).parts
    return not any(x.startswith(("_", ".")) for x in parts) and parts[0] not in SKIP_DIRS


def all_pages() -> list[Page]:
    out = []
    for path in sorted(ROOT.rglob("*.html")):
        if published(path):
            out.append(Page(path))
    return out


def lang_of(page: Page) -> str:
    return page.p.lang or "en"


def labels(lang: str) -> dict:
    return LABELS.get(lang, LABELS["en"])


# --------------------------------------------------------------------------- build (pure functions)

def content_hash(raw: str) -> str:
    """Hash of a page without its generated / boilerplate parts (marker blocks)."""
    stripped = MARKER_RE.sub(lambda m: f"<!-- {m.group(1)} -->", raw.replace("\r\n", "\n"))
    return hashlib.sha256(stripped.encode("utf-8")).hexdigest()[:16]


def today() -> str:
    return os.environ.get("SITE_TODAY") or dt.date.today().isoformat()


def read_sitemap() -> list[tuple[str, str]]:
    path = ROOT / "sitemap.xml"
    if not path.exists():
        return []
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    tree = ET.parse(path)
    return [(u.findtext("s:loc", "", ns).strip(), u.findtext("s:lastmod", "", ns).strip())
            for u in tree.getroot().findall("s:url", ns)]


def read_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def guide_meta(pages: list[Page]) -> list[dict]:
    """Metadata of every guide article (drafts included), newest first."""
    products = {}
    for pg in pages:
        for n in pg.nodes_of("SoftwareApplication"):
            products[n.get("@id")] = (n.get("name", ""), pg)
    out = []
    for pg in pages:
        if not pg.is_guide:
            continue
        art = pg.article or {}
        about = art.get("about", [])
        about = about if isinstance(about, list) else [about]
        prods = [products[a["@id"]] for a in about if isinstance(a, dict) and a.get("@id") in products]
        out.append({
            "page": pg, "title": art.get("headline") or (pg.p.h1[0] if pg.p.h1 else pg.rel),
            "description": (pg.meta("description") or [""])[0],
            "published": art.get("datePublished", ""), "modified": art.get("dateModified", ""),
            "lang": lang_of(pg), "products": prods, "draft": not pg.indexable,
        })
    out.sort(key=lambda g: (g["published"], g["title"]), reverse=True)
    return out


def fmt_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso[:10])
    except ValueError:
        return iso
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def rel_link(from_rel: str, to_rel: str) -> str:
    """Relative href from one page to another file (to_rel ending in '/' = folder)."""
    start = os.path.dirname(from_rel) or "."
    target = to_rel.rstrip("/") or "."
    r = os.path.relpath(target, start)
    if to_rel.endswith("/"):
        r = "./" if r == "." else r + "/"
    return r


def render_site_nav(pg: Page) -> str:
    lb = labels(lang_of(pg))
    home = rel_link(pg.rel, "index.html")
    guides = rel_link(pg.rel, GUIDE_DIR + "/")
    return (f'<nav class="site_nav" aria-label="Site"><a href="{home}">{lb["home"]}</a>'
            f'<span aria-hidden="true"> · </span><a href="{guides}">{lb["guides"]}</a></nav>')


def render_related(pg: Page, guides: list[dict]) -> str:
    public = [g for g in guides if not g["draft"]
              and any(p is pg or p.url == pg.url for _, p in g["products"])]
    lang = lang_of(pg)
    chosen = [g for g in public if g["lang"] == lang] or [g for g in public if g["lang"] == "en"]
    if not chosen:
        return '<section class="related_guides" hidden></section>'
    lb = labels(lang)
    items = "\n".join(
        f'        <li><a href="{rel_link(pg.rel, g["page"].rel)}">{html.escape(g["title"], quote=False)}</a></li>'
        for g in chosen)
    return ('<section class="related_guides" aria-labelledby="related-guides">\n'
            f'    <h2 class="h1" id="related-guides">{lb["related"]}</h2>\n    <ul>\n{items}\n    </ul>\n</section>')


def render_hub_list(hub: Page, guides: list[dict]) -> str:
    if not guides:
        return '<p class="g_empty">No guides yet.</p>'
    cards = []
    for g in guides:
        prods = ", ".join(html.escape(n) for n, _ in g["products"])
        lang = "" if g["lang"] == "en" else f' · {LANG_NAMES.get(g["lang"], g["lang"])}'
        badge = '<span class="g_badge">Draft</span> ' if g["draft"] else ""
        meta = f'Updated <time datetime="{g["modified"]}">{fmt_date(g["modified"])}</time>'
        if prods:
            meta += f" · {prods}"
        cards.append(
            f'    <li class="g_card"><a href="{rel_link(hub.rel, g["page"].rel)}"'
            f'{"" if g["lang"] == "en" else " hreflang=" + chr(34) + g["lang"] + chr(34)}>\n'
            f'        <span class="g_card_title">{badge}{html.escape(g["title"], quote=False)}</span>\n'
            f'        <span class="g_card_desc">{html.escape(g["description"], quote=False)}</span>\n'
            f'        <span class="g_card_meta">{meta}{lang}</span>\n'
            f'    </a></li>')
    return '<ul class="g_cards">\n' + "\n".join(cards) + "\n</ul>"


def render_hub_itemlist(hub: Page, guides: list[dict]) -> str:
    public = [g for g in guides if not g["draft"]]
    data = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "@id": hub.url + "#guides",
        "name": "Guides on mafu's repo",
        "numberOfItems": len(public),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": g["title"], "url": g["page"].url}
            for i, g in enumerate(public)],
    }
    body = json.dumps(data, ensure_ascii=False, indent=2)
    return f'<script type="application/ld+json">\n{body}\n</script>'


def replace_block(raw: str, name: str, inner: str) -> str:
    pat = re.compile(rf"(<!-- {re.escape(name)}:start -->)(.*?)(<!-- {re.escape(name)}:end -->)", re.S)
    m = pat.search(raw)
    if not m:
        return raw
    # keep the indentation of the start marker
    line_start = raw.rfind("\n", 0, m.start()) + 1
    indent = raw[line_start:m.start()] if raw[line_start:m.start()].strip() == "" else ""
    nl = "\r\n" if "\r\n" in raw else "\n"     # keep the file's own line endings
    body = nl.join((indent + l) if l else l for l in inner.split("\n"))
    return raw[: m.start()] + m.group(1) + nl + body + nl + indent + m.group(3) + raw[m.end():]


def build_outputs(pages: list[Page]) -> tuple[dict[Path, str], dict]:
    """Return {file: new content} for every generated file, plus the new state."""
    out: dict[Path, str] = {}
    guides = guide_meta(pages)
    hub_rel = f"{GUIDE_DIR}/index.html"

    # 1) marker blocks inside pages
    for pg in pages:
        raw = pg.raw
        raw = replace_block(raw, "site-nav", render_site_nav(pg))
        if pg.is_product:
            raw = replace_block(raw, "related-guides", render_related(pg, guides))
        if pg.rel == hub_rel:
            raw = replace_block(raw, "guides:list", render_hub_list(pg, guides))
            raw = replace_block(raw, "guides:itemlist", render_hub_itemlist(pg, guides))
        if raw != pg.raw:
            out[pg.path] = raw

    # 2) sitemap with stable lastmod
    old_entries = read_sitemap()
    old_lastmod = dict(old_entries)
    state = read_state()
    new_state = {}
    indexable = {pg.url: pg for pg in pages if pg.indexable}
    order = [u for u, _ in old_entries if u in indexable]
    order += sorted(u for u in indexable if u not in order)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in order:
        pg = indexable[u]
        h = content_hash(out.get(pg.path, pg.raw))
        prev = state.get(pg.rel)
        if prev and prev["hash"] == h:
            lastmod = prev["lastmod"]
        elif prev:
            lastmod = today()
        elif u in old_lastmod and old_lastmod[u]:
            lastmod = old_lastmod[u]          # adopt the existing sitemap date as the baseline
        else:
            art = pg.article or {}
            lastmod = (art.get("dateModified") or today())[:10]
        new_state[pg.rel] = {"hash": h, "lastmod": lastmod}
        lines += ["  <url>", f"    <loc>{html.escape(u)}</loc>", f"    <lastmod>{lastmod}</lastmod>", "  </url>"]
    lines.append("</urlset>")
    out[ROOT / "sitemap.xml"] = "\n".join(lines) + "\n"

    # 3) llms.txt Guides section
    llms_path = ROOT / "llms.txt"
    llms = read_raw(llms_path)
    public = [g for g in guides if not g["draft"]]
    section = ""
    if public:
        rows = []
        for g in public:
            suffix = "" if g["lang"] == "en" else f' ({LANG_NAMES.get(g["lang"], g["lang"])})'
            rows.append(f'- [{g["title"]}]({g["page"].url}){suffix}: {g["description"]}')
        hub = next((p for p in pages if p.rel == hub_rel), None)
        head = f"## Guides\n\n"
        if hub and hub.indexable:
            head += f"All guides: {hub.url}\n\n"
        section = head + "\n".join(rows) + "\n\n"
    llms_new = re.sub(r"## Guides\n.*?(?=^## |\Z)", "", llms, flags=re.S | re.M)
    if section:
        if re.search(r"^## Links", llms_new, re.M):
            llms_new = re.sub(r"^## Links", section + "## Links", llms_new, count=1, flags=re.M)
        else:
            llms_new = llms_new.rstrip("\n") + "\n\n" + section
    out[llms_path] = llms_new

    return out, new_state


# --------------------------------------------------------------------------- check

class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, where: str, msg: str):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str):
        self.warnings.append(f"{where}: {msg}")


def iter_strings(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_strings(v)
    elif isinstance(obj, str):
        yield obj


def check_urls_in_text(where: str, text: str, r: Report):
    allowed_exact = {OWNER_URL, PERSON_ID, REPO_SOURCE_URL, ORIGIN}
    for m in URL_RE.finditer(text):
        u = m.group(0).rstrip(".,;:")
        for old in LEGACY_BASES:
            if u.startswith(old):
                r.err(where, f"legacy base URL still used: {u}")
        if urlsplit(u).netloc != _base.netloc:
            continue
        if u in allowed_exact or u.startswith(BASE_URL):
            continue
        r.err(where, f"same-host URL outside BASE_URL: {u}")


def check_page(pg: Page, pages_by_url: dict[str, Page], r: Report):
    w = pg.rel
    raw_head = pg.raw.split("</head>")[0]

    if "{{" in pg.raw:
        r.err(w, "unfilled template token ({{...}})")
    if not pg.p.lang:
        r.err(w, "<html lang> missing")

    # GA4
    if ws(GA_SNIPPET) not in ws(raw_head):
        r.err(w, f"GA4 tag ({GA_ID}) missing or not identical to the standard snippet")
    else:
        ga_pos = ws(raw_head).find(ws(GA_SNIPPET))
        for marker in ("<title", "<link", "<script type=\"application/ld+json\""):
            pos = ws(raw_head).find(marker)
            if 0 <= pos < ga_pos:
                r.err(w, f"GA4 tag is not at the top of <head> (found {marker} before it)")
                break

    # title / description / h1
    if len(pg.p.titles) != 1 or not pg.p.titles[0]:
        r.err(w, f"needs exactly one non-empty <title> (found {len(pg.p.titles)})")
    desc = pg.meta("description")
    if len(desc) != 1 or not desc[0].strip():
        r.err(w, f"needs exactly one non-empty meta description (found {len(desc)})")
    if len(pg.p.h1) != 1:
        r.err(w, f"needs exactly one <h1> (found {len(pg.p.h1)})")

    # canonical / og:url
    if len(pg.canonicals) != 1:
        r.err(w, f"needs exactly one canonical (found {len(pg.canonicals)})")
    elif pg.canonicals[0] != pg.url:
        r.err(w, f"canonical {pg.canonicals[0]} is not its own URL {pg.url}")
    og = pg.meta("og:url", "property")
    if og and og[0] != pg.url:
        r.err(w, f"og:url {og[0]} is not its own URL")
    for key in ("og:title", "og:description", "og:image"):
        if not pg.meta(key, "property"):
            r.warn(w, f"{key} missing")

    # hreflang reciprocity
    alts = pg.alternates
    if alts:
        if alts.get(lang_of(pg)) != pg.url:
            r.err(w, f"hreflang set has no self-reference for lang={lang_of(pg)}")
        if "x-default" not in alts:
            r.err(w, "hreflang set has no x-default")
        for hl, u in alts.items():
            other = pages_by_url.get(u)
            if other is None:
                r.err(w, f"hreflang {hl} points to {u}, which is not a page in this site")
                continue
            if other.alternates != alts:
                r.err(w, f"hreflang not reciprocal with {other.rel} (its set differs)")
            if hl != "x-default" and lang_of(other) != hl:
                r.err(w, f"hreflang {hl} points to {other.rel}, whose <html lang> is {lang_of(other)}")

    # JSON-LD
    for e in pg.ld_errors:
        r.err(w, e)
    for s in iter_strings(pg.ld):
        if s.startswith(BASE_URL):
            target = local_for(s)
            if target is not None and not target.exists():
                r.err(w, f"JSON-LD refers to {s}, but {target.relative_to(ROOT)} does not exist")
    for n in pg.nodes():
        nid = n.get("@id", "")
        if nid and nid.startswith("http") and not (nid.startswith(BASE_URL) or nid == PERSON_ID):
            r.err(w, f"JSON-LD @id {nid} is not under BASE_URL")
    check_urls_in_text(w, pg.raw, r)

    # FAQ must be visible
    for faq in pg.nodes_of("FAQPage"):
        for q in faq.get("mainEntity", []):
            name = ws(q.get("name", ""))
            if name and name not in pg.text:
                r.err(w, f"FAQPage question not visible on the page: {name!r}")

    # local references (href/src/poster)
    for attr, v in pg.p.refs:
        if not v or v.startswith(("#", "http:", "https:", "mailto:", "javascript:", "data:", "//",
                                  "cydia:", "sileo:", "zbra:", "installer:", "tel:")):
            continue
        target = (pg.path.parent / v.split("#")[0].split("?")[0]).resolve()
        if v.split("#")[0].endswith("/") or target.is_dir():
            target = target / "index.html"
        if not target.exists():
            r.err(w, f"broken local {attr}: {v}")
        elif not published(target):
            if not pg.noindex:
                r.err(w, f"links to an unpublished file ({attr}={v}); GitHub Pages will not serve it")

    if "=\u201d" in pg.raw or "=\u201c" in pg.raw:
        n = pg.raw.count("=\u201d") + pg.raw.count("=\u201c")
        r.err(w, f"{n} attribute(s) quoted with curly quotes (e.g. target=\u201d_blank\u201d); use straight quotes")

    if pg.indexable and "g_draft" in pg.p.classes:
        r.err(w, "indexable page still shows the draft banner (class g_draft)")

    if pg.is_guide:
        check_guide(pg, r)


def check_guide(pg: Page, r: Report):
    w = pg.rel
    art = pg.article
    if not art:
        r.err(w, "guide has no Article/TechArticle JSON-LD")
        return
    for key in ("headline", "description", "datePublished", "dateModified", "author", "url"):
        if not art.get(key):
            r.err(w, f"Article.{key} missing")
    if art.get("url") != pg.url or art.get("mainEntityOfPage") != pg.url:
        r.err(w, "Article.url / mainEntityOfPage must equal the canonical URL")
    if pg.p.h1 and ws(art.get("headline", "")) != pg.p.h1[0]:
        r.err(w, f"Article.headline differs from <h1> ({art.get('headline')!r} vs {pg.p.h1[0]!r})")
    pub, mod = art.get("datePublished", ""), art.get("dateModified", "")
    if pub and mod and mod < pub:
        r.err(w, "dateModified is earlier than datePublished")
    for d in (pub, mod):
        if d and d not in pg.p.times:
            r.err(w, f"date {d} from JSON-LD is not shown in the byline (<time datetime>)")
    crumbs = pg.nodes_of("BreadcrumbList")
    if not crumbs:
        r.err(w, "guide has no BreadcrumbList")
    else:
        items = crumbs[0].get("itemListElement", [])
        if not items or items[-1].get("item") != pg.url:
            r.err(w, "BreadcrumbList last item must be the page URL")
    featured = [v for v in pg.p.videos if "g_video_featured" in v["attrs"].get("class", "")]
    vids = pg.nodes_of("VideoObject")
    if len(featured) > 1:
        r.err(w, "more than one featured video")
    if featured and not vids:
        r.err(w, "featured video present but no VideoObject JSON-LD")
    if vids and not featured:
        r.err(w, "VideoObject JSON-LD present but no featured <video class=g_video_featured>")
    if featured and vids:
        srcs = featured[0]["sources"] or [featured[0]["attrs"].get("src", "")]
        abs_srcs = {pg.url.rsplit("/", 1)[0] + "/" + s.lstrip("./") for s in srcs}
        if vids[0].get("contentUrl") not in abs_srcs:
            r.err(w, f"VideoObject.contentUrl {vids[0].get('contentUrl')} does not match the video source")
        for key in ("name", "description", "thumbnailUrl", "uploadDate"):
            if not vids[0].get(key):
                r.err(w, f"VideoObject.{key} missing")
    for v in pg.p.videos:
        a = v["attrs"]
        if "autoplay" in a and "muted" not in a:
            r.err(w, "video autoplays with sound")
        if "playsinline" not in a:
            r.err(w, "video without playsinline")
        if not a.get("poster"):
            r.err(w, "video without poster")


def run_check() -> int:
    r = Report()
    pages = all_pages()
    by_url = {pg.url: pg for pg in pages}
    for pg in pages:
        check_page(pg, by_url, r)

    # sitemap
    sm = read_sitemap()
    sm_urls = [u for u, _ in sm]
    for u in sm_urls:
        if sm_urls.count(u) > 1:
            r.err("sitemap.xml", f"duplicate entry {u}")
        pg = by_url.get(u)
        if pg is None:
            r.err("sitemap.xml", f"lists {u}, which is not a page")
        elif pg.noindex:
            r.err("sitemap.xml", f"lists noindex page {pg.rel}")
        elif not pg.indexable:
            r.err("sitemap.xml", f"lists {pg.rel}, whose canonical points elsewhere")
    for pg in pages:
        if pg.indexable and pg.url not in sm_urls:
            r.err("sitemap.xml", f"indexable page missing: {pg.rel}")
    check_urls_in_text("sitemap.xml", (ROOT / "sitemap.xml").read_text(encoding="utf-8"), r)

    # llms.txt / robots.txt
    for name in ("llms.txt", "robots.txt"):
        text = (ROOT / name).read_text(encoding="utf-8")
        check_urls_in_text(name, text, r)
        for m in URL_RE.finditer(text):
            u = m.group(0).rstrip(".,;:")
            if u.startswith(BASE_URL) and not u.endswith((".xml", ".txt")):
                pg = by_url.get(u.split("#")[0])
                if pg is None:
                    r.err(name, f"links to {u}, which is not a page")
                elif pg.noindex:
                    r.err(name, f"links to noindex page {pg.rel}")
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    if f"Sitemap: {BASE_URL}sitemap.xml" not in robots:
        r.err("robots.txt", f"no 'Sitemap: {BASE_URL}sitemap.xml' line")

    # guide hub vs articles
    hub = by_url.get(BASE_URL + GUIDE_DIR + "/")
    guides = guide_meta(pages)
    public = [g for g in guides if not g["draft"]]
    if hub is not None:
        if hub.indexable and not public:
            r.err(hub.rel, "hub is indexable but has no published guide (thin page): keep noindex until one is approved")
        if public and hub.noindex:
            r.err(hub.rel, "published guides exist but the hub is noindex: remove noindex")
        for g in guides:
            if g["draft"]:
                r.warn(hub.rel, f"draft guide is listed on the hub: {g['page'].rel} (publish or delete it before pushing)")
    for g in public:
        if hub is None or hub.noindex:
            pass

    # generated parts are up to date
    outputs, new_state = build_outputs(pages)
    for path, content in outputs.items():
        if read_raw(path) != content:
            r.err(path.relative_to(ROOT).as_posix(), "generated part is stale: run `python3 tools/site.py build`")
    if read_state() != new_state:
        r.err("tools/site-state.json", "stale (a page changed since the last build): run `python3 tools/site.py build`")

    for x in r.warnings:
        print("WARN  " + x)
    for x in r.errors:
        print("ERROR " + x)
    print(f"\n{len(pages)} pages checked: {len(r.errors)} error(s), {len(r.warnings)} warning(s). BASE_URL={BASE_URL}")
    return 1 if r.errors else 0


def run_build() -> int:
    pages = all_pages()
    for pg in pages:
        if pg.ld_errors:
            for e in pg.ld_errors:
                print(f"ERROR {pg.rel}: {e}")
            print("build stopped: fix the JSON-LD first")
            return 1
    outputs, new_state = build_outputs(pages)
    changed = []
    for path, content in outputs.items():
        if read_raw(path) != content:
            write_raw(path, content)
            changed.append(path.relative_to(ROOT).as_posix())
    if read_state() != new_state:
        STATE_FILE.write_text(json.dumps(new_state, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                              encoding="utf-8")
        changed.append(STATE_FILE.relative_to(ROOT).as_posix())
    print("updated: " + (", ".join(changed) if changed else "nothing (already up to date)"))
    return 0


# --------------------------------------------------------------------------- new / rebase

def run_new(slug: str, title: str, description: str, lang: str) -> int:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*(_ja|_zh_hans|_zh_hant)?", slug):
        print(f"ERROR slug must be lowercase-words-with-dashes (optional _ja/_zh_hans suffix): {slug}")
        return 1
    dest = ROOT / GUIDE_DIR / f"{slug}.html"
    if dest.exists():
        print(f"ERROR {dest.relative_to(ROOT)} already exists")
        return 1
    raw = TEMPLATE.read_text(encoding="utf-8")
    values = {"BASE_URL": BASE_URL, "OWNER_URL": OWNER_URL, "REPO_SOURCE_URL": REPO_SOURCE_URL,
              "SLUG": slug, "TITLE": title, "DESCRIPTION": description, "DATE": today(),
              "DATE_TEXT": fmt_date(today()), "LANG": lang}

    def fill(text: str, esc) -> str:
        return re.sub(r"\{\{(\w+)\}\}", lambda m: esc(values[m.group(1)]) if m.group(1) in values else m.group(0), text)

    parts = re.split(r'(<script type="application/ld\+json">.*?</script>)', raw, flags=re.S)
    out = []
    for i, part in enumerate(parts):
        if i % 2:   # JSON-LD: JSON string escaping
            out.append(fill(part, lambda s: json.dumps(s, ensure_ascii=False)[1:-1]))
        else:
            out.append(fill(part, lambda s: html.escape(s, quote=False).replace('"', "&quot;")))
    result = "".join(out)
    left = sorted(set(re.findall(r"\{\{(\w+)\}\}", result)))
    if left:
        print(f"ERROR unknown template tokens: {left}")
        return 1
    dest.write_text(result, encoding="utf-8")
    print(f"created {dest.relative_to(ROOT)} (noindex draft). Edit it, then run build and check.")
    return 0


def run_rebase(old: str) -> int:
    if not old.endswith("/"):
        print("ERROR --from must end with '/' like BASE_URL")
        return 1
    if old == BASE_URL:
        print("nothing to do: --from equals BASE_URL (edit BASE_URL first)")
        return 1
    old_origin = "{0.scheme}://{0.netloc}".format(urlsplit(old))
    pairs = [(old, BASE_URL), (old.rstrip("/"), REPO_SOURCE_URL),
             (old_origin + "/#person", PERSON_ID), (old_origin + "/", OWNER_URL)]
    changed = []
    web_files = {"sitemap.xml", "llms.txt", "robots.txt"}
    files = [p for p in ROOT.rglob("*") if p.is_file() and (
        (p.suffix == ".html" and published(p)) or p.relative_to(ROOT).as_posix() in web_files or p == TEMPLATE)]
    for path in files:
        text = read_raw(path)
        new = text
        for a, b in pairs:   # longest first (list is ordered that way)
            new = new.replace(a, b)
        if new != text:
            write_raw(path, new)
            changed.append(path.relative_to(ROOT).as_posix())
    print("rewritten: " + ", ".join(changed) if changed else "no file contained the old base")
    # Files read by package managers are left alone: moving them is a separate, device-tested decision.
    left = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")
            if p.is_file() and p not in files and published(p) and p.suffix in (".json", ".sh", "")
            and old_origin in p.read_text(encoding="utf-8", errors="ignore")]
    for extra in ("pack.sh", "Release"):
        if (ROOT / extra).exists() and old_origin in (ROOT / extra).read_text(encoding="utf-8", errors="ignore"):
            left.append(extra)
    if left:
        print("NOT rewritten (package-manager files, decide separately): " + ", ".join(sorted(set(left))))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("build")
    n = sub.add_parser("new")
    n.add_argument("slug")
    n.add_argument("--title", required=True)
    n.add_argument("--description", required=True)
    n.add_argument("--lang", default="en")
    rb = sub.add_parser("rebase")
    rb.add_argument("--from", dest="old", required=True)
    a = ap.parse_args()
    if a.cmd == "check":
        return run_check()
    if a.cmd == "build":
        return run_build()
    if a.cmd == "new":
        return run_new(a.slug, a.title, a.description, a.lang)
    return run_rebase(a.old)


if __name__ == "__main__":
    sys.exit(main())
