#!/usr/bin/env python3
"""Checks and generated parts for the static site (Python 3 standard library only).

    python3 tools/site.py check            # validate every page; exit 1 on any error
    python3 tools/site.py build            # regenerate sitemap.xml, the Guides part of llms.txt,
                                           # the guide hub list, the tweak lists (/tweak/ and the
                                           # language tops), related-guide boxes, and on tweak pages
                                           # the version line, the add-repo row and the JSON-LD
                                           # softwareVersion/dateModified (from tools/releases.json)
    python3 tools/site.py new <slug> --title "..." --description "..."
                                           # new draft guide guide/<slug>/index.html from guide/_template/

Layout (site root = repo root = BASE_URL):
    /                      English top          /ja/ /zh-hans/ /zh-hant/   language tops
    /tweak/                tweak hub (English)  /tweak/<slug>/             tweak pages
    /<lang>/tweak/<slug>/  translations         /guide/  /guide/<slug>/    guides
    Package-manager files keep their paths: Packages*, Release, CydiaIcon.png, sileo-featured.json,
    debs/, web/depictions/, web/images/ (and web/css/, web/js/ for the pages).
    tools/redirects.json maps every old HTML path to its new path (for the Cloudflare Worker).
    python3 tools/site.py rebase --from <old-base-url>
                                           # rewrite every absolute URL to BASE_URL (domain move)

All absolute URLs are derived from BASE_URL. Change it in ONE place (below), then run `rebase`.
Files and folders whose name starts with "_" or "." are not published by GitHub Pages (Jekyll)
and are skipped (guide/_template/ is a template, not a page).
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
BASE_URL = "https://mafu.dev/"
# Old bases that must no longer appear anywhere (fill in after a domain move, e.g. the github.io base).
LEGACY_BASES: tuple[str, ...] = ("https://m4fn3.github.io/",)
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
_base = urlsplit(BASE_URL)
ORIGIN = f"{_base.scheme}://{_base.netloc}"
OWNER_URL = ORIGIN + "/"                       # the author's home (Person.url)
PERSON_ID = ORIGIN + "/#person"                # Person @id used on every page
REPO_SOURCE_URL = BASE_URL.rstrip("/")         # what users type into Sileo/Zebra/Cydia
WEBSITE_ID = BASE_URL + "#website"
GUIDE_DIR = "guide"
TEMPLATE = ROOT / GUIDE_DIR / "_template" / "index.html"
TWEAK_DIR = "tweak"                                        # /tweak/<slug>/ (no /tweak/ list page: the home is the list)
REDIRECTS_FILE = ROOT / "tools" / "redirects.json"
BUY_LINKS_FILE = ROOT / "tools" / "buy-links.json"   # /buy/<slug> -> Ko-fi (served by the Worker, counted in its log)
RELEASES_FILE = ROOT / "tools" / "releases.json"     # latest version, its publish date and support text per tweak
LANGS = ["en", "ja", "zh-Hans", "zh-Hant"]                 # order of the footer language links
LANG_DIR = {"en": "", "ja": "ja/", "zh-Hans": "zh-hans/", "zh-Hant": "zh-hant/"}
TWEAK_ORDER = ["mikkyy-pro", "myrtle", "k2geisland", "k2gecamen", "k2ge3air", "k2ge3"]
LINE_TWEAKS = {"k2ge3air", "k2ge3"}                        # LINE is blocked in mainland China
NO_LINE_LANGS = {"zh-Hans"}
DISCONTINUED = {"k2ge3"}                                   # never promoted in "Other tweaks"
LANG_CODE = {"en": "EN", "ja": "JA", "zh-Hans": "简体", "zh-Hant": "繁體"}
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
    "en": {"related": "Related guides", "home": "Home", "guides": "Guides",
           "language": "Language",
           "more": "Other tweaks", "en_page": "English", "top": "top page",
           "add_repo": "Add the repo", "copy": "Copy", "copied": "Copied", "updated": "Updated {m} {y}",
           "discontinued": "Discontinued", "older": "Show older versions", "icon": "{n} icon"},
    "ja": {"related": "関連ガイド", "home": "ホーム", "guides": "ガイド",
           "language": "言語",
           "more": "ほかの tweak", "en_page": "英語", "top": "トップページ",
           "add_repo": "リポジトリを追加", "copy": "コピー", "copied": "コピーしました", "updated": "{y}年{n}月更新",
           "discontinued": "更新終了", "older": "以前のバージョンを表示", "icon": "{n} のアイコン"},
    "zh-Hans": {"related": "相关指南", "home": "首页", "guides": "指南",
           "language": "语言",
                "more": "其他插件", "en_page": "英文", "top": "首页",
                "add_repo": "添加软件源", "copy": "复制", "copied": "已复制", "updated": "{y}年{n}月更新",
                "discontinued": "已停止更新", "older": "显示更早的版本", "icon": "{n} 图标"},
    "zh-Hant": {"related": "相關指南", "home": "首頁", "guides": "指南",
           "language": "語言",
                "more": "其他插件", "en_page": "英文", "top": "首頁",
                "add_repo": "新增軟體源", "copy": "複製", "copied": "已複製", "updated": "{y}年{n}月更新",
                "discontinued": "已停止更新", "older": "顯示更早的版本", "icon": "{n} 圖示"},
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
        if tag == "link" and a.get("rel") in ("stylesheet", "icon", "apple-touch-icon"):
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
        return re.fullmatch(r"(?:(?:ja|zh-hans|zh-hant)/)?guide/[^/]+/index\.html", self.rel) is not None

    @property
    def tweak_slug(self) -> str | None:
        m = re.fullmatch(r"(?:(?:ja|zh-hans|zh-hant)/)?tweak/([^/]+)/index\.html", self.rel)
        return m.group(1) if m else None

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
    """Relative href from one page to another file. ".../index.html" and "x/" become folder links."""
    start = os.path.dirname(from_rel) or "."
    if to_rel.endswith("index.html"):
        to_rel = to_rel[: -len("index.html")]
    is_dir = to_rel == "" or to_rel.endswith("/")
    r = os.path.relpath(to_rel.rstrip("/") or ".", start)
    if is_dir:
        r = "./" if r == "." else r + "/"
    return r


def lang_top(lang: str) -> str:
    return LANG_DIR.get(lang, "") + "index.html"


def render_lang_notice(pg: Page) -> str:
    """The "also available in ..." notice script, only on pages that have a translation.
    (Navigation and language links live in the header; there is no footer nav.)"""
    lang = lang_of(pg)
    if any(k != "x-default" and k != lang for k in pg.alternates):
        return f'<script src="{rel_link(pg.rel, "web/js/lang-notice.js")}" defer></script>'
    return ""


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


GLOBE_SVG = ('<svg class="lang_globe" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" '
             'stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9.5"/>'
             '<path d="M2.5 12h19M12 2.5c2.6 2.7 3.9 5.9 3.9 9.5s-1.3 6.8-3.9 9.5c-2.6-2.7-3.9-5.9-3.9-9.5'
             's1.3-6.8 3.9-9.5z"/></svg>')


def lang_targets(pg: Page) -> list[tuple[str, str, bool]]:
    """(language, repo path, is_translation) for each language. The same page when a translation
    exists (from hreflang); otherwise that language's top page. Languages with no top are skipped."""
    alts = pg.alternates
    out = []
    for l in LANGS:
        target = local_for(alts[l]) if l in alts else None
        if l == lang_of(pg):
            out.append((l, pg.rel, True))
        elif target is not None and target.exists():
            out.append((l, target.relative_to(ROOT).as_posix(), True))
        elif (ROOT / lang_top(l)).exists():
            out.append((l, lang_top(l), False))
    return out


def render_site_header(pg: Page, show_guides: bool = True) -> str:
    lang = lang_of(pg)
    lb = labels(lang)
    here = pg.rel

    def nav_link(to: str, text: str, cls: str = "", icon: str = "") -> str:
        cur = ' aria-current="page"' if to == here else ""
        c = f' class="{cls}"' if cls else ""
        return f'<a{c} href="{rel_link(here, to)}"{cur}>{icon}{text}</a>'

    fav = f'<img src="{rel_link(here, "web/images/home-64.png")}" alt="" width="22" height="22">'
    nav = [nav_link(lang_top(lang), lb["home"], "site_head_home", fav)]
    if show_guides or pg.rel.startswith(GUIDE_DIR + "/"):   # no "Guides" link until a guide is public
        nav.append(nav_link(GUIDE_DIR + "/index.html", lb["guides"]))
    items = []
    for l, rel, translated in lang_targets(pg):
        cur = ' aria-current="true"' if l == lang else ""
        note = "" if translated else f' <small>{labels(l)["top"]}</small>'
        items.append(f'                <li><a href="{rel_link(here, rel)}" hreflang="{l}" lang="{l}"{cur}>'
                     f'{LANG_NAMES[l]}{note}</a></li>')
    return "\n".join([
        '<header class="site_head">',
        '    <nav class="site_head_nav" aria-label="Site">',
        *("        " + x for x in nav),
        '    </nav>',
        '    <div class="site_head_right">',
        '        <details class="lang_menu">',
        f'            <summary aria-label="{lb["language"]}: {LANG_NAMES[lang]}">{GLOBE_SVG}<span>{LANG_CODE[lang]}</span></summary>',
        '            <ul>',
        *items,
        '            </ul>',
        '        </details>',
        '        <a href="https://discord.gg/RbzSSrw" aria-label="Discord"><i style="color:#5865f2;" class="fa-brands fa-discord"></i></a>',
        '        <a href="https://twitter.com/m4fn3" aria-label="Twitter"><i style="color: #1d9bf0;" class="fa-brands fa-twitter"></i></a>',
        '        <a href="https://github.com/m4fn3" aria-label="GitHub"><i style="color: #171515;" class="fa-brands fa-github"></i></a>',
        '    </div>',
        '</header>',
        "<script>document.addEventListener('click',function(e){var d=document.querySelector('.lang_menu[open]');"
        "if(d&&!d.contains(e.target))d.removeAttribute('open');});</script>",
    ])


def render_other_tweaks(pg: Page, products: list[dict]) -> str:
    """Small cards for the other tweaks. LINE tweaks are only shown on LINE tweak pages,
    never in zh-Hans; discontinued tweaks are never shown."""
    lang = lang_of(pg)
    lb = labels(lang)
    me = pg.tweak_slug
    slugs = []
    for t in products:
        sl = t["slug"]
        if sl == me or sl in slugs or sl in DISCONTINUED:
            continue
        if sl in LINE_TWEAKS and (me not in LINE_TWEAKS or lang in NO_LINE_LANGS):
            continue
        slugs.append(sl)
    cards = []
    for sl in slugs:
        t = next((x for x in products if x["slug"] == sl and x["lang"] == lang), None) \
            or next((x for x in products if x["slug"] == sl and x["lang"] == "en"), None)
        if t is None:
            continue
        tag = "" if t["lang"] == lang else f' <small class="other_tweaks_lang">{lb["en_page"]}</small>'
        hl = "" if t["lang"] == lang else f' hreflang="{t["lang"]}"'
        cards.append(
            f'        <li><a href="{rel_link(pg.rel, t["page"].rel)}"{hl}>'
            f'<img src="{rel_link(pg.rel, t["icon"])}" width="40" height="40" alt="">'
            f'<span><b>{html.escape(t["name"], quote=False)}</b>{tag}'
            f'<small>{html.escape(t["desc"], quote=False)}</small></span></a></li>')
    if not cards:
        return '<section class="other_tweaks" hidden></section>'
    return ('<section class="other_tweaks" aria-labelledby="other-tweaks">\n'
            f'    <h2 class="h2" id="other-tweaks">{lb["more"]}</h2>\n    <ul>\n' + "\n".join(cards)
            + '\n    </ul>\n</section>')


def product_meta(pages: list[Page]) -> list[dict]:
    """Every tweak page: slug, language, name, one-line description, icon (repo path)."""
    out = []
    for pg in pages:
        if not (pg.is_product and pg.tweak_slug):
            continue
        app = next(n for n in pg.nodes_of("SoftwareApplication") if n.get("@id") == pg.url + "#app")
        desc = re.search(r'<p class="package_desc">(.*?)</p>', pg.raw, re.S)
        icon = re.search(r'<div class="package">\s*<img src="([^"]+)"', pg.raw)
        icon_rel = os.path.normpath(os.path.join(os.path.dirname(pg.rel), icon.group(1))) if icon else ""
        out.append({"page": pg, "slug": pg.tweak_slug, "lang": lang_of(pg), "name": app.get("name", ""),
                    "desc": ws(desc.group(1)) if desc else "", "icon": icon_rel.replace(os.sep, "/")})
    order = {s: i for i, s in enumerate(TWEAK_ORDER)}
    out.sort(key=lambda t: (order.get(t["slug"], 99), t["slug"]))
    return out


def tweak_choice(lang: str, products: list[dict]) -> list[dict]:
    """One list for a language top: every tweak in the English home's order, the page in `lang`
    when it exists, otherwise the English page. LINE tweaks never in zh-Hans."""
    out = []
    for slug in dict.fromkeys(t["slug"] for t in products):
        if lang in NO_LINE_LANGS and slug in LINE_TWEAKS:
            continue
        t = next((x for x in products if x["slug"] == slug and x["lang"] == lang), None) \
            or next((x for x in products if x["slug"] == slug and x["lang"] == "en"), None)
        if t is not None:
            out.append(t)
    return out


def render_package_list(pg: Page, items: list[dict]) -> str:
    """Same markup as the list on the English top page."""
    rows = []
    for t in items:
        hl = "" if t["lang"] == lang_of(pg) else f' hreflang="{t["lang"]}"'
        rows.append(
            f'        <a href="{rel_link(pg.rel, t["page"].rel)}"{hl}>\n'
            f'            <div class="package">\n'
            f'                <img src="{rel_link(pg.rel, t["icon"])}" alt="{html.escape(labels(lang_of(pg))["icon"].format(n=t["name"]))}">\n'
            f'                <div class="package_info">\n'
            f'                    <p class="package_name">{html.escape(t["name"], quote=False)}{"" if not hl else ' <span class="package_lang">EN</span>'}</p>\n'
            f'                    <p class="package_desc">{html.escape(t["desc"], quote=False)}</p>\n'
            f'                </div>\n'
            f'            </div>\n'
            f'        </a>')
    return '<ul>\n    <li>\n' + "\n".join(rows) + '\n    </li>\n</ul>'


def render_tweak_lists(pg: Page, products: list[dict]) -> str:
    return render_package_list(pg, tweak_choice(lang_of(pg), products))


def render_tweak_itemlist(pg: Page, products: list[dict]) -> str:
    items = tweak_choice(lang_of(pg), products)
    data = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "@id": pg.url + "#tweaks",
        "name": "Tweaks in mafu's repo",
        "numberOfItems": len(items),
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": t["name"], "url": t["page"].url}
                            for i, t in enumerate(items)],
    }
    return '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=2) + "\n</script>"


def read_releases() -> dict[str, dict]:
    if not RELEASES_FILE.exists():
        return {}
    return {k: v for k, v in json.loads(RELEASES_FILE.read_text(encoding="utf-8")).items() if not k.startswith("_")}


def vkey(v: str) -> tuple:
    return tuple(int(x) if x.isdigit() else x for x in re.split(r"[.\-~+]", v))


def packages_latest() -> dict[str, str]:
    """Highest Version of every package in the repo's Packages file."""
    out: dict[str, str] = {}
    path = ROOT / "Packages"
    if not path.exists():
        return out
    for blk in path.read_text(encoding="utf-8", errors="ignore").split("\n\n"):
        p = re.search(r"^Package: *(\S+)", blk, re.M)
        v = re.search(r"^Version: *(\S+)", blk, re.M)
        if p and v and (p.group(1) not in out or vkey(v.group(1)) > vkey(out[p.group(1)])):
            out[p.group(1)] = v.group(1)
    return out


def render_version_line(pg: Page, rel: dict | None) -> str:
    """The small line under the product name: version · updated month · support."""
    if not rel:
        return ""
    lb = labels(lang_of(pg))
    parts = [f'v{html.escape(rel["version"])}']
    if rel.get("date"):
        d = dt.date.fromisoformat(rel["date"])
        text = lb["updated"].format(m=d.strftime("%b"), y=d.year, n=d.month)
        parts.append(f'<time datetime="{rel["date"]}">{text}</time>')
    parts.append(html.escape(rel["compat"], quote=False) if rel.get("compat") else lb["discontinued"])
    # centre the line under the visible block: from the icon's left edge to the right edge of the longest
    # line of the name / tagline (a wrapped tagline is narrower than its box, so CSS alone cannot do it)
    script = ("<script>(function(){var m=document.currentScript.previousElementSibling,k=m.parentElement;"
              "function f(){var i=k.querySelector('img');if(!i)return;var L=i.getBoundingClientRect().left,R=0;"
              "k.querySelectorAll('.package_name,.package_desc').forEach(function(e){var r=document.createRange();"
              "r.selectNodeContents(e);Array.prototype.forEach.call(r.getClientRects(),function(c){if(c.width)R=Math.max(R,c.right);});});"
              "if(R<=L)return;m.style.marginLeft=(L-k.getBoundingClientRect().left)+'px';m.style.width=(R-L)+'px';}"
              "f();addEventListener('resize',f);if(document.fonts)document.fonts.ready.then(f);})();</script>")
    return '<p class="package_meta">' + " · ".join(parts) + "</p>\n" + script


LATEST_RE = re.compile(r'(<span class="latest_release" data-tweak="([a-z0-9-]+)">)(.*?)(</span>)')


def fill_latest(raw: str, lang: str, releases: dict) -> str:
    """<span class="latest_release" data-tweak="slug"> in comparison tables: newest version and its month
    from tools/releases.json, so "our side" of a table never goes stale after a release."""
    def one(m):
        rel = releases.get(m.group(2))
        if not rel or not rel.get("date"):
            return m.group(0)
        d = dt.date.fromisoformat(rel["date"])
        if lang == "en":
            text = f'{rel["version"]} ({d.strftime("%b")} {d.year})'
        elif lang == "ja":
            text = f'{rel["version"]}（{d.year}年{d.month}月）'
        else:
            text = f'{rel["version"]}（{d.year} 年 {d.month} 月）'
        return m.group(1) + text + m.group(4)
    return LATEST_RE.sub(one, raw)


def render_add_repo(pg: Page) -> str:
    """Add-the-repo row under the Buy area: Sileo / Zebra buttons and the copyable source URL."""
    lb = labels(lang_of(pg))
    src = REPO_SOURCE_URL
    img = lambda name: rel_link(pg.rel, f"web/images/{name}")
    return "\n".join([
        f'<div class="add_repo" role="group" aria-label="{lb["add_repo"]}">',
        f'    <span class="add_repo_label">{lb["add_repo"]}</span>',
        f'    <a class="add_repo_btn" href="sileo://source/{src}"><img src="{img("Sileo.webp")}" alt="" width="20" height="20">Sileo</a>',
        f'    <a class="add_repo_btn" href="zbra://sources/add/{src}"><img src="{img("Zebra.webp")}" alt="" width="20" height="20">Zebra</a>',
        f'    <span class="add_repo_src"><code>{src}</code><button type="button" class="add_repo_copy" data-url="{src}" data-done="{lb["copied"]}">{lb["copy"]}</button></span>',
        '</div>',
        "<script>document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.add_repo_copy');"
        "if(!b||!navigator.clipboard)return;navigator.clipboard.writeText(b.dataset.url).then(function(){var t=b.textContent;"
        "b.textContent=b.dataset.done;setTimeout(function(){b.textContent=t;},1500);});});</script>",
    ])


def sync_app_ld(raw: str, rel: dict | None) -> str:
    """softwareVersion / dateModified of the SoftwareApplication node, right after operatingSystem."""
    nl = "\r\n" if "\r\n" in raw else "\n"
    raw = re.sub(r'[ \t]*"(?:softwareVersion|dateModified)": "[^"\n]*",\r?\n', "", raw)
    if not rel:
        return raw
    m = re.search(r'^([ \t]*)"operatingSystem": "[^"\n]*",\r?\n', raw, re.M)
    if not m:
        return raw
    ind = m.group(1)
    add = f'{ind}"softwareVersion": "{rel["version"]}",{nl}'
    if rel.get("date"):
        add += f'{ind}"dateModified": "{rel["date"]}",{nl}'
    return raw[: m.end()] + add + raw[m.end():]


def read_buy_links() -> dict[str, str]:
    if not BUY_LINKS_FILE.exists():
        return {}
    return json.loads(BUY_LINKS_FILE.read_text(encoding="utf-8"))


def read_redirects() -> dict[str, str]:
    if not REDIRECTS_FILE.exists():
        return {}
    return json.loads(REDIRECTS_FILE.read_text(encoding="utf-8"))


def build_outputs(pages: list[Page]) -> tuple[dict[Path, str], dict]:
    """Return {file: new content} for every generated file, plus the new state."""
    out: dict[Path, str] = {}
    guides = guide_meta(pages)
    products = product_meta(pages)
    hub_rel = f"{GUIDE_DIR}/index.html"
    releases = read_releases()

    # 1) marker blocks inside pages
    for pg in pages:
        raw = pg.raw
        if pg.is_product and pg.tweak_slug:
            rel = releases.get(pg.tweak_slug)
            raw = replace_block(raw, "version-line", render_version_line(pg, rel))
            raw = replace_block(raw, "add-repo", render_add_repo(pg))
            raw = sync_app_ld(raw, rel)
        raw = fill_latest(raw, lang_of(pg), releases)
        raw = replace_block(raw, "lang-notice", render_lang_notice(pg))
        raw = replace_block(raw, "site-header", render_site_header(pg, any(not g["draft"] for g in guides)))
        if pg.is_product:
            raw = replace_block(raw, "other-tweaks", render_other_tweaks(pg, products))
        raw = replace_block(raw, "tweaks:list", render_tweak_lists(pg, products))
        raw = replace_block(raw, "tweaks:itemlist", render_tweak_itemlist(pg, products))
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
    # after a move, a page keeps the state (and so the lastmod) of its old path
    for old, new in read_redirects().items():
        old_rel, new_rel = old.lstrip("/"), new.lstrip("/") + ("index.html" if new.endswith("/") else "")
        if old_rel in state and new_rel not in state:
            state[new_rel] = dict(state[old_rel], hash="moved")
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
        if prev and prev["hash"] in (h, "moved"):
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

    # zoom must stay possible
    for m in pg.p.metas:
        if m.get("name") == "viewport" and re.search(r"user-scalable\s*=\s*no|maximum-scale", m.get("content", "")):
            r.err(w, "viewport blocks zooming (user-scalable=no / maximum-scale): use width=device-width, initial-scale=1")
    # screenshots need real alt text, not "screenshot 3"
    for m in re.finditer(r'<img\b[^>]*\balt="([^"]*)"', pg.raw):
        if re.search(r"(?i)screenshot \d|スクリーンショット ?\d|截图 ?\d|截圖 ?\d", m.group(1)):
            r.err(w, f"placeholder alt text: {m.group(1)!r} (describe what the image shows)")
    if pg.is_product and pg.tweak_slug:
        for marker in ("version-line", "add-repo"):
            if f"<!-- {marker}:start -->" not in pg.raw:
                r.err(w, f"product page without the <!-- {marker}:start/end --> block")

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

    # buy buttons: /buy/<slug> only (the Worker forwards to Ko-fi); structured data keeps the Ko-fi URL
    buy = read_buy_links()
    for m in re.finditer(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>', pg.raw):
        tag, href = m.group(0), m.group(1)
        if re.match(r"https?://(www\.)?ko-fi\.com/", href):
            r.err(w, f"direct Ko-fi link in the page: {href} (use /buy/<slug>)")
        if href.startswith("/buy/"):
            slug = href[len("/buy/"):].strip("/")
            if slug not in buy:
                r.err(w, f"{href}: slug not in tools/buy-links.json")
            if 'rel="nofollow"' not in tag:
                r.err(w, f'{href}: buy link without rel="nofollow"')

    # local references (href/src/poster)
    for attr, v in pg.p.refs:
        if not v or v.startswith(("#", "http:", "https:", "mailto:", "javascript:", "data:", "//",
                                  "cydia:", "sileo:", "zbra:", "installer:", "tel:", "/buy/")):
            continue
        base = ROOT if v.startswith("/") else pg.path.parent
        target = (base / v.lstrip("/").split("#")[0].split("?")[0]).resolve()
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


def _app(pg: Page) -> dict:
    return next((n for n in pg.nodes_of("SoftwareApplication") if n.get("@id") == pg.url + "#app"), {})


def _numbers(s: str) -> list[str]:
    return sorted(set(re.findall(r"\d+(?:\.\d+)?", s or "")))


def _preview_imgs(pg: Page) -> list[str]:
    """Preview media file names; a localized copy (name_ja.PNG) counts as the same image."""
    return [re.sub(r"_(?:ja|zh_?hans|zh_?hant|zh|tw)(?=\.\w+$)", "", os.path.basename(m), flags=re.I).lower()
            for m in re.findall(r'<div class="detail_preview">\s*<(?:img|video)[^>]*\bsrc="([^"]+)"', pg.raw)]


def _preview_norm(urls) -> list[str]:
    return [re.sub(r"_(?:ja|zh_?hans|zh_?hant|zh|tw)(?=\.\w+$)", "", u, flags=re.I).lower() for u in (urls or [])]


def check_translations(pages: list[Page], r: Report):
    """Translated tweak pages carry the same facts as the English page, and every page of a tweak
    lists every language version of it in hreflang (plus x-default = English)."""
    by_slug: dict[str, dict[str, Page]] = {}
    for pg in pages:
        if pg.tweak_slug and pg.is_product:
            by_slug.setdefault(pg.tweak_slug, {})[lang_of(pg)] = pg
    for slug, versions in by_slug.items():
        en = versions.get("en")
        if en is None:
            for pg in versions.values():
                r.err(pg.rel, f"translated tweak page without an English page tweak/{slug}/")
            continue
        if len(versions) > 1:
            want = {l: p.url for l, p in versions.items()}
            want["x-default"] = en.url
            for pg in versions.values():
                if pg.alternates != want:
                    missing = sorted(set(want) - set(pg.alternates))
                    extra = sorted(set(pg.alternates) - set(want))
                    r.err(pg.rel, f"hreflang set must list every language version of {slug} "
                                  f"(missing {missing}, unexpected {extra}, or wrong URLs)")
        ea = _app(en)
        e_offer = ea.get("offers") or {}
        e_price = re.search(r'<div class="purchase">\s*<p>(.*?)</p>', en.raw, re.S)
        e_faq = sum(len(f.get("mainEntity", [])) for f in en.nodes_of("FAQPage"))
        for lang, pg in versions.items():
            if lang == "en":
                continue
            w = pg.rel
            a = _app(pg)
            if not a:
                r.err(w, "no SoftwareApplication node with @id <url>#app")
                continue
            if a.get("inLanguage") != lang:
                r.err(w, f"SoftwareApplication.inLanguage {a.get('inLanguage')!r} is not the page language {lang}")
            for f in pg.nodes_of("FAQPage"):
                if f.get("inLanguage") != lang:
                    r.err(w, f"FAQPage.inLanguage {f.get('inLanguage')!r} is not the page language {lang}")
            for key in ("softwareVersion", "dateModified", "image", "applicationCategory", "screenshot"):
                same = (_preview_norm(a.get(key)) == _preview_norm(ea.get(key))) if key == "screenshot" \
                    else a.get(key) == ea.get(key)
                if not same:
                    r.err(w, f"JSON-LD {key} differs from the English page")
            offer = a.get("offers") or {}
            for key in ("price", "priceCurrency", "url", "availability"):
                if offer.get(key) != e_offer.get(key):
                    r.err(w, f"Offer.{key} {offer.get(key)!r} differs from the English page ({e_offer.get(key)!r})")
            if _numbers(a.get("operatingSystem", "")) != _numbers(ea.get("operatingSystem", "")):
                r.err(w, f"operatingSystem numbers differ from the English page: {a.get('operatingSystem')!r}")
            price = re.search(r'<div class="purchase">\s*<p>(.*?)</p>', pg.raw, re.S)
            # same JPY amount and USD hint as the English page; zh writes the hint as "USD", never 美元
            # ("≈4.99 美元" gets read as 4.99 RMB)
            ok = bool(price) == bool(e_price) and (not price or _numbers(price.group(1)) == _numbers(e_price.group(1)))
            if price and "美元" in price.group(1):
                ok = False
            if not ok:
                r.err(w, "visible price line differs from the English page (JPY amount and USD hint; zh: USD, not 美元)")
            if (f'href="/buy/{slug}"' in pg.raw) != (f'href="/buy/{slug}"' in en.raw):
                r.err(w, "buy button differs from the English page")
            n_faq = sum(len(f.get("mainEntity", [])) for f in pg.nodes_of("FAQPage"))
            if n_faq != e_faq:
                r.err(w, f"FAQ has {n_faq} questions, the English page {e_faq}")
            if _preview_imgs(pg) != _preview_imgs(en):
                r.err(w, "preview images/videos differ from the English page (same files, same order)")
            crumbs = pg.nodes_of("BreadcrumbList")
            if crumbs:
                items = crumbs[0].get("itemListElement", [])
                if not items or items[0].get("item") != BASE_URL + LANG_DIR.get(lang, ""):
                    r.err(w, "BreadcrumbList must start at the language top")
                if not items or items[-1].get("item") != pg.url:
                    r.err(w, "BreadcrumbList last item must be the page URL")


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

    # tools/buy-links.json: every slug is a tweak page, every target a Ko-fi shop URL
    buy = read_buy_links()
    if not buy:
        r.err("tools/buy-links.json", "missing or empty")
    slugs = {pg.tweak_slug for pg in pages if pg.tweak_slug}
    for slug, url in buy.items():
        if not re.fullmatch(r"https://ko-fi\.com/s/[0-9a-f]+", url):
            r.err("tools/buy-links.json", f"{slug}: not a ko-fi.com shop URL: {url}")
        if slug not in slugs:
            r.err("tools/buy-links.json", f"{slug}: no tweak page /tweak/{slug}/")
    for pg in pages:
        for o in pg.nodes_of("Offer") + [n.get("offers") for n in pg.nodes_of("SoftwareApplication") if isinstance(n.get("offers"), dict)]:
            u = (o or {}).get("url", "")
            if pg.tweak_slug and u and u != buy.get(pg.tweak_slug):
                r.err(pg.rel, f"Offer.url {u} differs from tools/buy-links.json for {pg.tweak_slug}")
    if "Disallow: /buy/" not in (ROOT / "robots.txt").read_text(encoding="utf-8"):
        r.err("robots.txt", "no 'Disallow: /buy/' line")

    # old URLs (tools/redirects.json) must all land on a real page
    redirects = read_redirects()
    if not redirects:
        r.err("tools/redirects.json", "missing or empty")
    for old, new in redirects.items():
        if not (old.startswith("/") and new.startswith("/")):
            r.err("tools/redirects.json", f"paths must start with '/': {old} -> {new}")
            continue
        target = local_for(BASE_URL + new.lstrip("/"))
        if target is None or not target.exists():
            r.err("tools/redirects.json", f"{old} -> {new}: no page at the new path")
        elif not published(target):
            r.err("tools/redirects.json", f"{old} -> {new}: the new path is not published")
        old_file = ROOT / (old.lstrip("/") + ("index.html" if old.endswith("/") else ""))
        if old_file.exists() and not old.endswith("index.html"):
            r.err("tools/redirects.json", f"{old} still exists as a file; it would be served instead of moving")
        if new in redirects:
            r.err("tools/redirects.json", f"redirect chain: {old} -> {new} -> {redirects[new]}")

    # language folders match <html lang>; LINE tweaks have no zh-Hans page
    for pg in pages:
        first = pg.rel.split("/")[0]
        expected = next((l for l, d in LANG_DIR.items() if d and d.rstrip("/") == first), "en")
        if lang_of(pg) != expected and not (expected == "en" and pg.rel.startswith(("web/", "guide/_"))):
            r.err(pg.rel, f"<html lang={lang_of(pg)}> but the folder says {expected}")
        if pg.tweak_slug in LINE_TWEAKS and lang_of(pg) in NO_LINE_LANGS:
            r.err(pg.rel, "LINE tweak page in a language where LINE is not available (decision 2026-12-09)")

    check_translations(pages, r)

    # tools/releases.json: one entry per tweak, version = the newest in Packages
    releases = read_releases()
    latest = packages_latest()
    for slug in sorted({pg.tweak_slug for pg in pages if pg.is_product and pg.tweak_slug}):
        rel = releases.get(slug)
        if not rel:
            r.err("tools/releases.json", f"no entry for {slug}")
            continue
        if latest.get(rel.get("package", "")) != rel.get("version"):
            r.err("tools/releases.json", f"{slug}: version {rel.get('version')} but Packages has "
                  f"{latest.get(rel.get('package', ''))} for {rel.get('package')} (update version and date)")
        if rel.get("date"):
            try:
                dt.date.fromisoformat(rel["date"])
            except ValueError:
                r.err("tools/releases.json", f"{slug}: date {rel['date']!r} is not YYYY-MM-DD")

    # comparison tables: every latest_release span names a tweak with a dated release
    for pg in pages:
        for m in LATEST_RE.finditer(pg.raw):
            rel = releases.get(m.group(2))
            if not rel or not rel.get("date"):
                r.err(pg.rel, f'latest_release "{m.group(2)}" has no dated entry in tools/releases.json')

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
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        print(f"ERROR slug must be lowercase-words-with-dashes: {slug}")
        return 1
    if lang != "en":
        # The template's relative links are written for /guide/<slug>/; a translation lives one folder
        # deeper (/ja/guide/<slug>/). Copy the English page by hand for now and fix ../ depths.
        print("ERROR only --lang en is supported by `new` (translations: copy the English guide into "
              f"{LANG_DIR.get(lang, '?')}guide/<slug>/index.html and add hreflang to both)")
        return 1
    dest = ROOT / GUIDE_DIR / slug / "index.html"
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
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_raw(dest, result)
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
