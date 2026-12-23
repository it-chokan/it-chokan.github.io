#!/usr/bin/env python3
"""Build the static site into _site/. (v24)
v24: reach. One share card (1200x630) per issue / article / week / leak week / motto -> _site/static/cards/ (Pillow,
     redrawn each build; any failure falls back to static/ogp.png) / og:image size + alt / max-image-preview:large /
     share bar on issue + motto pages (shared URLs carry ?ref=share) / "read every morning" box on motto + leak week pages /
     glossary JSON inlined per page holds only the terms found on that page (page size about 1/4) / RSS pubDate in RFC 822.
v23: もっとIT朝刊 /motto/ (motto/YYYY-MM-DD.html = <!--meta {json}--> + body fragment, written by the VPS task it-chokan-motto)
     -> /motto/<date>.html wrapped with head/foot + /motto/ list + band under the issue cover + footer link + sitemap.
v22: 号外「個人情報 漏えい年表」/leaks/ (every <ul class="leaks"> line, newest first, search + filter chips,
     static/leaks.js) + /leaks/<monday>.html (week, biggest first, for the Saturday 11:00 SNS post) + /leaks/leaks.json
     (data for the VPS gogai video) / band under the cover of every issue (this week N leaks) / footer link.
v21: IT朝刊くん育成 (weekly reader poll). Poll box under 完読 on every issue + /kun/ page (current look, poll,
     history). Data and images: static/kun/ (state.json etc., written by the VPS task it-chokan-kun). Votes =
     GoatCounter events "kun-vote-<poll id>-<a|b|c>" (1 per browser, localStorage). Footer link "IT朝刊くん".
v20: comparison pages show official sources ("sources": [[label, https-url]]) / links to comparison pages are URL-encoded.
v19: weekly digest pages /weekly/<monday>.html + /weekly/ (articles of the week by category with 1-line summaries,
     terms of the week; CollectionPage + ItemList JSON-LD) / comparison pages /glossary/vs/<a>-vs-<b>.html from
     glossary.json "comparisons" (summary, table, analogy, how to use; FAQPage JSON-LD), linked from both term pages
     and the glossary index / footer links to the weekly digest / llms.txt lists both.
v18: AI search (LLMO). Glossary term pages answer first ("Xとは、...のことです。"), show last-updated date + editor,
     optional "easy" field (たとえるなら), FAQ (visible + FAQPage JSON-LD), WebPage JSON-LD with dateModified,
     related terms by co-occurrence / article + issue pages: term list rendered in static HTML (readable without JS;
     hidden by CSS once glossary.js fills #gllist) / robots.txt names AI search bots explicitly / /llms.txt /
     about page: citation policy.
v17: glossary index made compact (title + term count badge, one-line search bar with clear button, no hint text),
     current page highlighted in the nav on /glossary/, nav label "検索" -> "記事検索".
v16: glossary index search box (static/glossary_search.js). Filters terms by term / full name / aliases / short
     (NFKC, lowercase, katakana = hiragana). ?q= supported. No hit -> link to the article search.
v15: Bing Webmaster verification meta (msvalidate.01) / IndexNow: key file at the site root and
     _indexnow/urls.json (pages changed today or yesterday JST) for the workflow to ping after deploy.
v14: article pages /t/<date>-<id>.html (one topic per page, stable id = article data-id, else the topic number) /
     <section class="deep"> inside an article = shown only on the article page (issue page stays a 5-min read) /
     article page: facts open, matched sources, related past articles (same product names / terms), share bar
     (X, LINE, Threads, Bluesky, Facebook, Hatena, copy, native share), follow + bookmark box, link to the issue /
     meta "corrections" (note box + dateModified) and "withdrawn" (noindex stub page) /
     search + glossary point to article pages / sitemap includes article pages.
v13: SEO. Issues are kept forever (archive LIST still shows the last KEEP_DAYS days) /
     search covers the last SEARCH_DAYS days / glossary pages: /glossary/ + one page per term
     ("<term>とは") listing the issues that used it / tooltip sheet links to the term page /
     WebSite JSON-LD alternateName "it-chokan" + publisher logo / sitemap includes glossary.
v12: follow buttons add Instagram / Facebook / TikTok (X on by default). Empty string in config.json "follow" hides a button.
     TikTok stays hidden until the username is changed to it_chokan (after 2026-12-15).
v11: kandoku card note adds "private browsing loses stamps when closed".
Inputs: config.json, glossary.json, posts/YYYY-MM-DD.html (first line: <!--meta {json} -->), static/
Optional: site_ids.json {"google_site_verification": "", "goatcounter": "", "show_counter": false}
SITE_URL: env SITE_URL, else derived from GITHUB_REPOSITORY (owner/repo) -> https://owner.github.io/repo/
v6: sitemap.xml, robots.txt, NewsArticle JSON-LD, about page, Search Console meta, GoatCounter tag.
v7: allowlist HTML sanitizer, Content-Security-Policy meta, counter script as static file.
v8: top page = today's issue in full / archive page (last 90 days, missing weekdays = "休刊") /
    /latest/ redirect (fixed URL for QR & SNS) / 404 page that leads to today's issue /
    cache-busting ?v=hash on static assets / publish time 07:00 JST / recovered-issue badge /
    posts older than KEEP_DAYS are ignored (the VPS publish script deletes them).
v10: issue page = cover (date + 3 lines with 1-line summaries + "3 lines OK / read all 5 min") /
     kandoku card (完読！ + 朝刊スタンプ, cumulative titles 新人/記者/デスク/編集長/主筆, stamps in localStorage only) /
     reading bar (bottom) / "this is an old issue -> latest" band / logo icon recolored by title /
     web app manifest (home screen opens the top page) / /latest/ now redirects to the top page.
v9: full-text search. search.json (one entry per topic, NFKC-normalized plain text) + /search/ page
    + static/search.js (substring AND match, works for Japanese without word splitting).
"""
import json, os, re, shutil, html, pathlib, unicodedata, hashlib
from urllib.parse import quote
from datetime import datetime, date, timedelta, timezone
from html.parser import HTMLParser
from email.utils import format_datetime

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / "_site"
cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8-sig"))
glossary = json.loads((ROOT / "glossary.json").read_text(encoding="utf-8-sig"))
_ids = ROOT / "site_ids.json"
ids = json.loads(_ids.read_text(encoding="utf-8-sig")) if _ids.exists() else {}
GSV = (ids.get("google_site_verification") or "").strip()
BSV = (ids.get("bing_site_verification") or "5C3F5D5BE8B834C431D19F72735A5C58").strip()   # v15: Bing Webmaster Tools
INDEXNOW_KEY = (ids.get("indexnow_key") or "01b867e2fd5b788622345cbfa5a5fe3b").strip()   # v15: public by design
GC = (ids.get("goatcounter") or "").strip()
SHOW_COUNTER = bool(ids.get("show_counter")) and bool(GC)
# v10: official SNS (config.json "follow" overrides; empty string hides a button)
FOLLOW = {"x": "https://x.com/it_chokan", "threads": "https://www.threads.com/@it_chokan",
          "instagram": "https://www.instagram.com/it_chokan", "facebook": "https://www.facebook.com/it.chokan",
          "tiktok": "", "bluesky": "https://bsky.app/profile/it-chokan.bsky.social"} | (cfg.get("follow") or {})
ICON_SRC = ROOT / "static" / "icon" / "source.png"   # square brand icon; rank variants are generated at build time
HAS_ICON = False                                     # set by make_icons()

JST = timezone(timedelta(hours=9))
PUB_TIME = "T07:00:00+09:00"   # publish time of the daily post (JST)
KEEP_DAYS = 90                 # archive LIST length (days, including today). v13: issue pages are never deleted
SEARCH_DAYS = 365              # v13: search.json covers this many days (keeps the search page light)
CLOSED_AFTER_HOUR = 10         # today's issue is shown as 休刊 only after 10:00 JST
_now = os.environ.get("BUILD_NOW_JST")  # for tests: "2026-11-10T09:00"
NOW = datetime.fromisoformat(_now).replace(tzinfo=JST) if _now else datetime.now(JST)
TODAY = NOW.date()
CUTOFF = TODAY - timedelta(days=KEEP_DAYS - 1)
WD = "月火水木金土日"

def site_url():
    u = os.environ.get("SITE_URL")
    if u:
        return u.rstrip("/") + "/"
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        owner, name = repo.split("/", 1)
        if name.lower() == f"{owner.lower()}.github.io":
            return f"https://{owner.lower()}.github.io/"
        return f"https://{owner.lower()}.github.io/{name}/"
    return "http://localhost:8000/"

BASE = site_url()

def jdate(d):
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return f"{d.month}月{d.day}日（{WD[d.weekday()]}）"

# Title rules: one topic per line, max 3 lines, each line <= 30 width units
# (full-width char = 2, half-width = 1 -> about 15 Japanese chars)
# A line starting with "T:" is a tech topic (blue marker + TECH badge).
TITLE_MAX_LINES = 3
TITLE_MAX_WIDTH = 30

def _w(ch):
    return 2 if unicodedata.east_asian_width(ch) in "WFA" else 1

def title_lines(title, slug=""):
    raw = [x.strip() for x in title.split("／") if x.strip()]
    if len(raw) > TITLE_MAX_LINES:
        print(f"WARN {slug}: title has {len(raw)} lines, keeping {TITLE_MAX_LINES}")
        raw = raw[:TITLE_MAX_LINES]
    out = []
    for ln in raw:
        kind = "sec"
        if ln[:2] in ("T:", "T："):
            kind, ln = "tech", ln[2:].strip()
        if sum(_w(c) for c in ln) > TITLE_MAX_WIDTH:
            print(f"WARN {slug}: title line too long, truncated: {ln}")
            acc, cut = 0, ""
            for c in ln:
                if acc + _w(c) > TITLE_MAX_WIDTH - 2:
                    break
                acc += _w(c)
                cut += c
            ln = cut + "…"
        out.append((ln, kind))
    return out

def title_plain(title):
    return " / ".join(t for t, _ in title_lines(title))

def title_html(title, slug=""):
    return "".join('<span class="line ' + k + '">' + html.escape(t) + '</span>' for t, k in title_lines(title, slug))


# ---- v7: allowlist sanitizer for AI-written post HTML ----
ALLOWED = {
    "h2": {"class", "id"}, "h3": set(), "span": {"class"}, "b": set(), "strong": set(), "em": set(), "br": set(),
    "article": {"class", "data-sev", "data-tag", "data-short", "data-id"}, "header": set(), "section": {"class"},
    "p": {"class"}, "ul": {"class"}, "ol": set(), "li": set(), "dl": {"class"}, "dt": set(), "dd": set(),
    "a": {"href"}, "script": {"type", "id"},
}
VOID = {"br"}
DROP_WITH_CONTENT = {"script", "style", "iframe", "object", "embed", "svg", "math", "template", "noscript", "form", "textarea", "select"}
SAFE_VAL = re.compile(r"^[^<>\"`]*$")

class Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.removed, self.skip, self.in_json = [], [], 0, False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            if a.get("type") == "application/json" and a.get("id") == "post-terms" and not self.skip:
                self.in_json, self.json_buf = True, []
            else:
                self.removed.append("script"); self.skip += 1
            return
        if self.skip:
            if tag in DROP_WITH_CONTENT: self.skip += 1
            return
        if tag in DROP_WITH_CONTENT:
            self.removed.append(tag); self.skip += 1; return
        if tag not in ALLOWED:
            self.removed.append(tag); return
        parts = [tag]
        for k, v in attrs:
            if k not in ALLOWED[tag] or v is None or not SAFE_VAL.match(v):
                self.removed.append(f"{tag}@{k}"); continue
            if tag == "a" and k == "href" and not re.match(r"^https?://", v, re.I):
                self.removed.append("a@href(non-http)"); continue
            parts.append(f'{k}="{html.escape(html.unescape(v), quote=True)}"')
        if tag == "a":
            parts.append('rel="noopener noreferrer"')
        self.out.append("<" + " ".join(parts) + ">")
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in ALLOWED and tag not in VOID and not self.skip:
            self.out.append(f"</{tag}>")
    def handle_endtag(self, tag):
        if tag == "script" and self.in_json:
            raw = "".join(self.json_buf); self.in_json = False
            try:
                terms = json.loads(raw)
                clean = [{k: str(t.get(k, "")) for k in ("term", "full", "short", "long")} | {"aliases": [str(x) for x in t.get("aliases", [])]}
                         for t in terms if isinstance(t, dict) and t.get("term")]
                self.out.append('<script type="application/json" id="post-terms">' + json.dumps(clean, ensure_ascii=False).replace("<", "\\u003c") + "</script>")
            except Exception:
                self.removed.append("post-terms(invalid json)")
            return
        if self.skip:
            if tag in DROP_WITH_CONTENT: self.skip -= 1
            return
        if tag in ALLOWED and tag not in VOID:
            self.out.append(f"</{tag}>")
    def handle_data(self, d):
        if self.in_json: self.json_buf.append(d); return
        if not self.skip: self.out.append(html.escape(html.unescape(d), quote=False))
    def handle_entityref(self, name):
        if not self.skip and not self.in_json: self.out.append(f"&{name};")
    def handle_charref(self, name):
        if not self.skip and not self.in_json: self.out.append(f"&#{name};")
    def handle_comment(self, d):
        pass

def sanitize(body, slug=""):
    s = Sanitizer(); s.feed(body); s.close()
    if s.removed:
        print(f"WARN {slug}: sanitizer removed: {sorted(set(s.removed))}")
    return "".join(s.out)

CSP = ("default-src 'self'; script-src 'self' https://gc.zgo.at; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data: https://*.goatcounter.com; "
       "connect-src 'self' https://*.goatcounter.com; object-src 'none'; base-uri 'self'; form-action 'none'")

MAX_TOPICS = 6
CAT_LABEL = {"cat-incident": "インシデント", "cat-tech": "新技術"}

def enhance_body(body, slug=""):
    """Assign ids to topics, fold facts into <details>, and build TOC + category tabs."""
    items, cat, n = [], "cat-incident", 0
    out, pos = [], 0
    tok = re.compile(r'<h2 class="part" id="(cat-[a-z]+)"|<article class="topic"([^>]*)>|<dl class="facts">(.*?)</dl>', re.S)
    for m in tok.finditer(body):
        out.append(body[pos:m.start()])
        if m.group(1):
            cat = m.group(1)
            out.append(m.group(0))
        elif m.group(2) is not None:
            n += 1
            attrs = m.group(2)
            tag = (re.search(r'data-tag="([^"]*)"', attrs) or [None, ""])[1]
            short = (re.search(r'data-short="([^"]*)"', attrs) or [None, ""])[1]
            if not short:
                h3 = re.search(r"<h3>(.*?)</h3>", body[m.end():], re.S)
                short = re.sub(r"<[^>]+>", "", h3.group(1)) if h3 else f"topic {n}"
            items.append((n, cat, short, tag))
            out.append(f'<article class="topic" id="t{n}"{attrs}>')
        else:
            out.append(f'<details class="more"><summary>詳細（対象・バージョン）</summary><dl class="facts">{m.group(3)}</dl></details>')
        pos = m.end()
    out.append(body[pos:])
    if n > MAX_TOPICS:
        print(f"WARN {slug}: {n} topics (max {MAX_TOPICS})")
    toc = '<nav class="toc" aria-label="今日のトピック"><h2>今日のトピック</h2><ol>'
    for i, c, short, tag in items:
        chip = f'<span class="tag">{html.escape(tag)}</span>' if tag else ""
        toc += f'<li class="{c}"><a href="#t{i}"><span class="tt">{short}</span>{chip}</a></li>'
    toc += "</ol></nav>"
    cats = [c for c in CAT_LABEL if f'id="{c}"' in body]
    tabs = ""
    if len(cats) > 1:
        tabs = '<nav class="tabs" aria-label="カテゴリ">' + "".join(
            f'<a href="#{c}" data-cat="{c}">{CAT_LABEL[c]}<span>{sum(1 for it in items if it[1] == c)}</span></a>' for c in cats) + "</nav>"
    return toc, tabs, "".join(out), items

esc = html.escape
FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=M+PLUS+Rounded+1c:wght@400;700;800&family=JetBrains+Mono:wght@500;700&display=swap">'

# ---- v8: cache busting ----
VER = {}

def asset(rel, name):
    v = VER.get(name)
    return f"{rel}static/{name}" + (f"?v={v}" if v else "")

def jsonld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"

def head(title, desc, url, rel, og_type="article", extra="", robots="", card=""):
    tw = f'<meta name="twitter:site" content="@{esc(cfg["x_handle"])}">' if cfg.get("x_handle") else ""
    gsv = f'<meta name="google-site-verification" content="{esc(GSV)}">' if GSV else ""
    gsv += f'<meta name="msvalidate.01" content="{esc(BSV)}">' if BSV else ""
    gc = f'<script data-goatcounter="https://{esc(GC)}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>' if GC else ""
    rb = f'<meta name="robots" content="{robots or "max-image-preview:large"}">'   # v24
    img = CARD_URL.get(card) or f"{BASE}static/ogp.png"
    canon = f'<link rel="canonical" href="{url}">' if url else ""
    icons = (f'<link rel="manifest" href="{BASE}manifest.webmanifest"><meta name="theme-color" content="#FDD446">'
             + (f'<link rel="icon" type="image/png" href="{BASE}static/icon/icon-192.png"><link rel="apple-touch-icon" href="{BASE}static/icon/icon-192.png">' if HAS_ICON else ""))
    logo = (f'<img class="logo-ic" id="logoic" src="{rel}static/icon/rank0.png" width="40" height="40" alt="">' if HAS_ICON
            else '<span class="prompt">&gt;_</span>')
    return f"""<!doctype html>
<html lang="ja"><head>
<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{CSP}"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">{rb}
{canon}
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(cfg['site_title'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url or BASE}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)}">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary_large_image">{tw}{gsv}
<link rel="alternate" type="application/rss+xml" title="{esc(cfg['site_title'])}" href="{BASE}feed.xml">
{FONTS}
<link rel="stylesheet" href="{asset(rel, 'style.css')}">{icons}{extra}{gc}
</head><body><div class="wrap">
<div class="mast"><a href="{rel}"><p class="logo">{logo}{esc(cfg['site_title'])}<span class="rank-chip" id="rankchip" hidden></span></p></a><span class="tag">// security × tech, every morning</span></div>
<nav class="navlinks" aria-label="サイト内"><a href="{rel}">今日の朝刊</a><a href="{rel}archive/">バックナンバー</a><a href="{rel}glossary/">用語集</a><a href="{rel}search/">記事検索</a></nav>
"""

def foot(rel):
    return f"""<footer>記事は公開時点の情報です。対応する前に、出典の公式発表を確認してください。黄色いマーカーの用語はタップで解説が出ます。<br><a href="{rel}archive/">バックナンバー</a> ・ <a href="{rel}glossary/">用語集</a> ・ <a href="{rel}weekly/">週まとめ</a> ・ <a href="{rel}leaks/">漏えい年表</a> ・ <a href="{rel}motto/">もっとIT朝刊</a> ・ <a href="{rel}kun/">IT朝刊くん</a> ・ <a href="{rel}about.html">このサイトについて</a></footer>
</div></body></html>"""

SHEET = """<div class="sheet" id="sheet" hidden role="dialog" aria-live="polite"><div class="in">
<div class="t"><b id="sT"></b><i id="sF" hidden></i></div><p class="s" id="sS"></p><p id="sL"></p><a id="sG" class="sg" hidden>この用語をくわしく →</a>
<div class="ctrl"><button class="btn" id="sX" type="button">閉じる</button></div>
</div></div>"""

def counter_html(rel):
    if not SHOW_COUNTER:
        return ""
    return f'<p class="views" id="views" hidden></p><script src="{asset(rel, "counter.js")}" defer></script>\n'

COUNTER_JS = """(()=>{const e=document.getElementById('views');if(!e)return;
fetch('https://%s.goatcounter.com/counter/'+encodeURIComponent(location.pathname)+'.json')
.then(r=>r.ok?r.json():null).then(j=>{if(j&&j.count){e.textContent='\\u3053\\u306e\\u8a18\\u4e8b\\u306f '+j.count+' \\u56de\\u8aad\\u307e\\u308c\\u307e\\u3057\\u305f';e.hidden=false}}).catch(()=>{})})();
"""

def load_posts():
    posts = []
    for p in sorted((ROOT / "posts").glob("*.html"), reverse=True):
        try:
            d = date.fromisoformat(p.stem)
        except ValueError:
            print(f"WARN skip (bad file name): {p.name}")
            continue
        txt = p.read_text(encoding="utf-8-sig")
        m = re.match(r"\s*<!--meta\s+(\{.*?\})\s*-->", txt, re.S)
        if not m:
            raise SystemExit(f"meta missing: {p}")
        meta = json.loads(m.group(1))
        if meta.get("date") != p.stem:
            print(f"WARN {p.stem}: meta date {meta.get('date')} differs from file name; using file name")
            meta["date"] = p.stem
        meta["slug"] = p.stem
        meta["body"] = sanitize(txt[m.end():], p.stem)
        posts.append(meta)
    return posts

def recovered_note(p):
    if not p.get("recovered"):
        return ""
    when = p.get("published_jst", "")
    when = f"（{esc(when)} 掲載）" if when else ""
    return f'<p class="recovered">この号は配信トラブルのため、遅れて掲載しました{when}。</p>\n'

# ---- v24: share cards (og:image) / per-page glossary / morning box ----
CARD_URL = {}   # key -> absolute url. keys: i-<date> issue, t-<slug> article, w-<monday>, l-<monday>, m-<slug>
_NO_HEAD = set("、。，．・：；！？!?)）」』】〕％%ーぁぃぅぇぉっゃゅょァィゥェォッャュョ々〜")
_NO_TAIL = set("（(「『【〔")

def gl_for(gl, page):
    """Glossary JSON with only the terms whose name or alias is on this page (glossary.js matches the same way)."""
    txt = html.unescape(re.sub(r"<[^>]+>", "", page))
    terms = [t for t in gl["terms"] if any(k in txt for k in [t["term"], *(t.get("aliases") or [])])]
    return json.dumps(dict(gl, terms=terms), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

def morning_box(rel):
    return ('<section class="fbox" aria-label="毎朝読む"><p class="fb-h">ITニュースは、毎朝5分で。</p>'
            '<p class="fb-s">IT朝刊は平日の朝7時に、その日に知るべきセキュリティ事件と新技術を、用語解説つきで届けます。</p>'
            f'<div class="fb-cta"><a class="fb-main" href="{rel}">今日の朝刊を読む<small>毎朝7時に更新</small></a></div>'
            f'<p class="kd-follow-h">明日の朝刊も受け取る</p><div class="kd-follow">{follow_links()}</div></section>\n')

def make_cards(posts):
    try:
        _make_cards(posts)
    except Exception as e:   # never fail the build: pages fall back to static/ogp.png
        CARD_URL.clear()
        print(f"WARN cards skipped: {type(e).__name__}: {e}")

def _make_cards(posts):
    import glob
    from PIL import Image, ImageDraw, ImageFont
    fonts = sorted(glob.glob("/usr/share/fonts/**/*Sans*CJK*Bold*", recursive=True)) or sorted(glob.glob("/usr/share/fonts/**/*CJK*Bold*", recursive=True))
    if not fonts:
        print("WARN cards skipped: no CJK font")
        return
    fcache = {}
    def F(n):
        if n not in fcache:
            fcache[n] = ImageFont.truetype(fonts[0], n, index=0)
        return fcache[n]
    INK, YEL, DOT, RED, BLUE, NAVY = "#14213d", "#fdd446", "#f6c21c", "#e5262b", "#2563ff", "#14213d"
    W, H = 1200, 630
    cdir = OUT / "static" / "cards"
    cdir.mkdir(parents=True, exist_ok=True)
    kun = None
    kp = ROOT / "static" / "kun" / "current.png"
    if kp.exists():
        kun = Image.open(kp).convert("RGBA")
        kun = kun.crop(kun.getbbox())
    def base(bg, dot):
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        for j, y in enumerate(range(0, H + 30, 30)):
            for x in range(0 if j % 2 else 15, W + 30, 30):
                d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=dot)
        d.rounded_rectangle([44, 116, 1172, 602], 28, fill=INK if bg != NAVY else "#000000")
        d.rounded_rectangle([32, 104, 1160, 590], 28, fill="#ffffff", outline=INK, width=6)
        return im
    bases = {"y": base(YEL, DOT), "n": base(NAVY, "#22345c"), "r": base(RED, "#cf1b20")}
    def wrap(text, font, width):
        toks = re.findall(r"[A-Za-z0-9][A-Za-z0-9.,+#/_-]*[万億件人%]?|[ァ-ヴー]{2,9}|.", text)
        lines, cur = [], ""
        for t in toks:
            if cur and font.getlength(cur + t) > width and t[0] not in _NO_HEAD:
                back = ""
                while len(cur) > 1 and cur[-1] in _NO_TAIL:
                    back, cur = cur[-1] + back, cur[:-1]
                lines.append(cur.strip())
                cur = back + t.lstrip()
            else:
                cur += t
        return lines + ([cur.strip()] if cur.strip() else [])
    def fit(text, width, sizes, maxl):
        for n in sizes:
            ls = wrap(text, F(n), width)
            if len(ls) <= maxl and all(F(n).getlength(x) <= width + n for x in ls):
                return n, ls
        ls = ls[:maxl]
        ls[-1] = ls[-1][:-1] + "…"
        return n, ls
    def card(key, theme, badge, right, draw):
        im = bases[theme].copy()
        d = ImageDraw.Draw(im)
        fg = INK if theme == "y" else "#ffffff"
        d.text((36, 52), badge, font=F(50), fill=fg, anchor="lm")
        d.text((1156, 54), right, font=F(34), fill=fg, anchor="rm")
        sig = draw(im, d)
        if kun:
            k = kun.resize((round(kun.width * 236 / kun.height), 236), Image.LANCZOS)
            im.paste(k, (1146 - k.width, 346), k)
        d.text((68, 556), "it-chokan.github.io", font=F(26), fill="#5d6b85", anchor="lm")
        name = re.sub(r"[^A-Za-z0-9-]", "-", key) + ".png"
        im.quantize(64, dither=Image.Dither.NONE).save(cdir / name)
        CARD_URL[key] = f"{BASE}static/cards/{name}?v=" + hashlib.sha1((theme + badge + right + sig).encode()).hexdigest()[:8]
    def rows(items, y0=140, step=128, size=56):
        """items: [(text, color)] numbered lines; lines beside the character are kept clear of it"""
        def draw(im, d):
            for i, (t, col) in enumerate(items):
                y = y0 + i * step
                wid = 960 if y + 90 < 346 else 780
                n, ls = fit(t, wid, range(size, 35, -2), 1) if F(size - 14).getlength(t) <= wid else fit(t, wid, range(44, 29, -2), 2)
                d.ellipse([64, y + 8, 124, y + 68], fill=col)
                d.text((94, y + 37), str(i + 1), font=F(38), fill="#ffffff", anchor="mm")
                for k, x in enumerate(ls):
                    d.text((146, y + 38 + (k * 2 - len(ls) + 1) * n * .62), x, font=F(n), fill=INK, anchor="lm")
            return "|".join(t for t, _ in items)
        return draw
    def headline(tag, col, text):
        def draw(im, d):
            w = F(32).getlength(tag) + 40
            d.rounded_rectangle([64, 134, 64 + w, 186], 26, fill=col)
            d.text((64 + w / 2, 159), tag, font=F(32), fill="#ffffff", anchor="mm")
            for n in range(72, 37, -4):   # the lower lines are narrower: the character stands there
                ls = wrap(text, F(n), 806)
                if len(ls) * n * 1.32 <= 330:
                    break
            for i, x in enumerate(ls[:6]):
                d.text((66, 206 + i * n * 1.32), x, font=F(n), fill=INK)
            return tag + text
        return draw
    for p in posts:
        ls = title_lines(p["title"])
        card("i-" + p["slug"], "y", "けさのIT朝刊", jdate(p["date"]), rows([(t, BLUE if k == "tech" else RED) for t, k in ls]))
        for t in topics_of(p):
            tech = t["cat"] == "cat-tech"
            card("t-" + t["slug"], "y", "IT朝刊", jdate(p["date"]), headline(CAT_JA.get(t["cat"], "ニュース"), BLUE if tech else RED, t["head"]))
    weeks = {}
    for p in posts:
        dd = date.fromisoformat(p["date"])
        weeks.setdefault((dd - timedelta(days=dd.weekday())).isoformat(), []).append(p)
    for mon, ps in weeks.items():
        ps = sorted(ps, key=lambda p: p["date"])
        a, b = date.fromisoformat(ps[0]["date"]), date.fromisoformat(ps[-1]["date"])
        tp = [t for p in ps for t in topics_of(p)]
        card("w-" + mon, "y", f"ITニュース 週まとめ {len(tp)}件", f"{a.month}/{a.day}〜{b.month}/{b.day}",
             rows([(t["short"], BLUE if t["cat"] == "cat-tech" else RED) for t in tp[:3]]))
    lw = {}
    for x in LEAKS:
        lw.setdefault(x["wk"], []).append(x)
    for mon, its in lw.items():
        big, seen = [], set()
        for x in sorted(its, key=lambda x: -x["v"]):
            if x["org"] not in seen:
                seen.add(x["org"])
                big.append(x)
        card("l-" + mon, "r", f"号外 個人情報の漏えい {len(its)}件", leak_span(mon, its),
             rows([(f'{x["org"]} {x["n"] or "件数不明"}', RED) for x in big[:3]]))
    for m in MOTTO:
        card("m-" + m["slug"], "n", f"もっとIT朝刊 #{m.get('no', '')}", jdate(m["date"]), headline("図で解説", NAVY, m["title"]))
    # default card for the other pages
    card("site", "y", "IT朝刊", "平日 毎朝7時", headline("無料・5分で読める", RED, "ITニュースを毎朝5分で。専門用語はタップで解説"))
    shutil.copy(cdir / "site.png", OUT / "static" / "ogp.png")
    print(f"cards: {len(CARD_URL)} images")

# ---- v10: cover / kandoku card / reading bar ----
def _txt(fragment):
    t = re.sub(r"<script\b.*?</script>", "", fragment, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t)).strip()

def first_sentence(article_html, limit=50):
    m = re.search(r'<p class="what">(.*?)</p>', article_html, re.S)
    if not m:
        return ""
    t = _txt(m.group(1))
    cut = t.find("。")
    t = t[:cut + 1] if cut >= 0 else t
    return t if len(t) <= limit else t[:limit - 1] + "…"

def read_minutes(body):
    parts = re.findall(r'<p class="(?:what|ex|act)">(.*?)</p>|<ul class="leaks">(.*?)</ul>', body, re.S)
    chars = sum(len(html.unescape(_txt(a or b))) for a, b in parts)
    return max(1, min(9, -(-chars // 400)))

def cover_html(p, body, items, rel, is_current, latest):
    arts = {int(n): inner for n, inner in re.findall(r'<article class="topic" id="t(\d+)"[^>]*>(.*?)</article>', body, re.S)}
    pools = {"sec": [n for n, c, _, _ in items if c == "cat-incident"], "tech": [n for n, c, _, _ in items if c == "cat-tech"]}
    used, rows = set(), []
    for i, (line, kind) in enumerate(title_lines(p["title"], p["slug"]), 1):
        pool = [n for n in pools[kind] if n not in used] or [n for n, *_ in items if n not in used]
        n = pool[0] if pool else None
        if n: used.add(n)
        sub = first_sentence(arts.get(n, "")) if n else ""
        tech = '<span class="cv-tech">新技術</span>' if kind == "tech" else ""
        rows.append(f'<a class="cv-row {kind}" href="#t{n or 1}"><span class="cv-no">{i}</span>'
                     f'<span class="cv-tx"><span class="cv-h">{tech}{esc(line)}</span><span class="cv-s">{sub}</span></span></a>')
    mins = read_minutes(body)
    band = ""
    if not is_current and latest:
        band = (f'<a class="latest-band" href="{rel}">これは{jdate(p["date"])}号です。'
                f'<b>最新号（{jdate(latest["date"])}）はこちら →</b></a>\n')
    badge = "平日 毎朝7時の最新号" if is_current else "バックナンバー"
    return band + f"""<section class="cover" aria-label="けさの3行">
<p class="cv-badge">{badge}</p>
<p class="cv-date">{jdate(p["date"]).replace("（", '<small>（').replace("）", "）</small>")}</p>
<p class="cv-sub">けさの3行 <span>ここまで1分</span></p>
<h1 class="cv-lines">{"".join(rows)}</h1>
<div class="cv-cta"><a href="#kandoku" class="cv-quick">3行でOK<small>{"スタンプだけ押す" if is_current else "最後へ"}</small></a><a href="#t1" class="cv-all">{mins}分で全部読む<small>{len(items)}本・用語つき</small></a></div>
</section>
""", mins

def kandoku_html(p, rel, is_current):
    share = share_html(f"{BASE}posts/{p['slug']}.html", f"IT朝刊 {jdate(p['date'])}号｜{title_plain(p['title'])}", "この号")   # v24
    fl = [(k, lab) for k, lab in (("x", "X"), ("threads", "Threads"), ("instagram", "Instagram"), ("facebook", "Facebook"), ("tiktok", "TikTok"), ("bluesky", "Bluesky")) if FOLLOW.get(k)]
    btns = "".join(f'<a href="{esc(FOLLOW[k])}" rel="noopener" target="_blank">{lab}</a>' for k, lab in fl)
    btns += f'<a href="{BASE}feed.xml">RSS</a>'
    head_t = "けさのIT、これで全部です。" if is_current else "この号は、これで全部です。"
    note = "" if is_current else '<p class="kd-old">スタンプは最新号を完読すると押されます。</p>'
    return f"""<section class="kandoku" id="kandoku" aria-label="完読">
<p class="kd-stamp">完読！</p>
<p class="kd-head">{head_t}</p>
<p class="kd-next" id="kdnext">次号は 平日の朝7:00 に届きます</p>
<div class="kd-card">
<p class="kd-title">朝刊スタンプ <span id="kdcount"></span></p>
<div class="kd-week" id="kdweek"></div>
<p class="kd-rank" id="kdrank">最新号を完読すると、スタンプが押されます。</p>
{note}<p class="kd-note">記録はこの端末のブラウザだけに保存されます。プライベートブラウズでは、閉じると消えます。</p>
</div>
<div class="kun" id="kunpoll" hidden></div>
{share}<p class="kd-follow-h">明日の朝刊も受け取る</p>
<div class="kd-follow">{btns}</div>
<p class="kd-bm">ブックマークは <a href="{BASE}">トップページ</a> へ。毎朝7時に最新号へ切り替わります。</p>
<div class="kd-btns"><button type="button" id="kdshare" hidden>けさの3行をシェア</button>
<details class="kd-home"><summary>ホーム画面に追加</summary><p>iPhone（Safari）: 共有ボタン → 「ホーム画面に追加」<br>Android（Chrome）: 右上の︙ → 「ホーム画面に追加」<br>追加したアイコンからは、いつでも最新号が開きます。</p></details></div>
<p class="kd-msg" id="kdmsg" aria-live="polite"></p>
</section>
"""

def issue_data(p, rel, is_current, mins, issue_dates):
    d = {"date": p["date"], "current": is_current, "min": mins, "issues": issue_dates,
         "top": BASE, "icon": f"{rel}static/icon/" if HAS_ICON else "",
         "url": f"{BASE}posts/{p['slug']}.html?ref=share",
         "share": "けさのIT朝刊（" + jdate(p["date"]) + "）\n" + "\n".join(f"{i}. {t}" for i, (t, _) in enumerate(title_lines(p["title"]), 1))}
    return '<script type="application/json" id="issue-data">' + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + "</script>"

RBAR = """<div class="rbar" id="rbar" hidden><div class="rb-l"><span class="rb-track"><i id="rbfill"></i></span><span id="rbtext"></span></div><a class="rb-btn" id="rbbtn" href="#kandoku">フォロー</a></div>"""

def render_issue(p, rel, url, gl_json, is_top=False, extra_head="", latest=None, issue_dates=()):
    """Full issue page. Used for posts/YYYY-MM-DD.html and for the top page."""
    toc, tabs, body, items = enhance_body(DEEP_RE.sub("", p["body"]), p["slug"])
    is_current = bool(latest) and latest["date"] == p["date"]
    tps = topics_of(p)
    _k = iter(range(len(tps)))
    def _tlink(m):
        i = next(_k, None)
        if i is None:
            return m.group(0)
        return (f'<p class="tp-link"><a href="{rel}t/{tps[i]["slug"]}.html">この記事のページ（共有・関連記事）›</a></p></article>')
    body = re.sub(r"</article>", _tlink, body)
    pub = p.get("published_jst") or (p["date"] + PUB_TIME)
    ld = jsonld({
        "@context": "https://schema.org", "@type": "NewsArticle",
        "headline": title_plain(p["title"])[:110],
        "description": p["summary"],
        "datePublished": p["date"] + PUB_TIME,
        "dateModified": modified_of(p, pub if "T" in pub else p["date"] + PUB_TIME),
        "inLanguage": "ja",
        "mainEntityOfPage": f"{BASE}posts/{p['slug']}.html",
        "url": f"{BASE}posts/{p['slug']}.html",
        "image": [CARD_URL.get("i-" + p["slug"]) or f"{BASE}static/ogp.png"],
        "author": {"@type": "Organization", "name": cfg["site_title"], "url": BASE},
        "publisher": PUBLISHER,
        "about": [re.sub(r"<[^>]+>", "", s) for _, _, s, _ in items],
    })
    meta_date = f'<meta name="it-chokan-date" content="{p["date"]}">'
    if is_top:
        page = head(f"{cfg['site_title']}｜{title_plain(p['title'])}", p["summary"], url, rel, "website",
                    extra=extra_head + ld + meta_date, card="i-" + p["slug"])
    else:
        page = head(f"{title_plain(p['title'])}｜{cfg['site_title']} {p['date']}", p["summary"], url, rel,
                    extra=ld + meta_date, card="i-" + p["slug"])
    cover, mins = cover_html(p, body, items, rel, is_current, latest)
    page += recovered_note(p)
    page += corrections_html(p)
    page += cover
    page += leak_band(rel, LEAKS, p["date"])   # v22
    page += motto_band(rel, p["date"])   # v23
    page += counter_html(rel)
    page += toc + tabs
    page += f'<div id="article">{body}</div>\n'
    page += ('<section class="gl"><h2>この記事の用語</h2><ul id="gllist"></ul>'
             + static_terms(set().union(*[t["terms"] for t in topics_of(p)]), rel) + '</section>\n')
    page += kandoku_html(p, rel, is_current)
    page += f'<p class="more-issues"><a href="{rel}archive/">過去の朝刊を見る</a> ・ <a href="{rel}glossary/">IT用語集</a></p>\n'
    tail = (f'</div>{SHEET}{RBAR}<script type="application/json" id="glossary-data">{gl_for(gl_json, page)}</script>'
            + issue_data(p, rel, is_current, mins, issue_dates) +
            f'<script src="{asset(rel, "glossary.js")}"></script><script src="{asset(rel, "nav.js")}"></script><script src="{asset(rel, "stamp.js")}"></script>'
            f'<script src="{asset(rel, "kun.js")}" data-rel="{rel}"></script><script src="{asset(rel, "topic.js")}"></script>'
            '<a href="#" class="totop" id="totop" hidden aria-label="上へ戻る">▲</a></body>')
    page += foot(rel).replace("</div></body>", tail)
    return page

def archive_rows(posts):
    """Weekdays from the first issue (or CUTOFF) to today. Missing weekdays = 休刊."""
    by_date = {p["date"]: p for p in posts}
    if not posts:
        return []
    first = max(min(date.fromisoformat(p["date"]) for p in posts), CUTOFF)
    rows, d = [], TODAY
    while d >= first:
        key = d.isoformat()
        if key in by_date:
            rows.append((d, by_date[key]))
        elif d.weekday() < 5:
            if d < TODAY or NOW.hour >= CLOSED_AFTER_HOUR:
                rows.append((d, None))
        d -= timedelta(days=1)
    return rows

# ---- v9: full-text search ----
def _plain(fragment):
    t = re.sub(r"<script\b.*?</script>", " ", fragment, flags=re.S)
    t = re.sub(r"</(p|li|dd|dt|h3|ul|dl)>", " ", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t)
    t = unicodedata.normalize("NFKC", t)
    return re.sub(r"\s+", " ", t).strip()

def search_entries(p):
    """One entry per topic. Ids t1..tN follow the same order as enhance_body()."""
    out = []
    arts = re.findall(r'<article class="topic"([^>]*)>(.*?)</article>', p["body"], re.S)
    for n, (attrs, inner) in enumerate(arts, 1):
        h3 = re.search(r"<h3>(.*?)</h3>", inner, re.S)
        h = _plain(h3.group(1)) if h3 else f"topic {n}"
        body = inner[h3.end():] if h3 else inner
        tag = (re.search(r'data-tag="([^"]*)"', attrs) or [None, ""])[1]
        tp = topics_of(p)
        u = f"t/{tp[n-1]['slug']}.html" if n <= len(tp) else f"posts/{p['slug']}.html#t{n}"
        out.append({"d": p["date"], "u": u, "h": h, "g": tag, "x": _plain(DEEP_RE.sub("", body))})
    w = re.search(r'<section class="words">(.*?)</section>', p["body"], re.S)
    if w:
        out.append({"d": p["date"], "u": f"posts/{p['slug']}.html", "h": "今日のキーワード", "g": "", "x": _plain(re.sub(r"<h2>.*?</h2>", "", w.group(1), flags=re.S))})
    return out

SEARCH_BODY = f"""<h1 class="title"><span class="line sec">記事を検索</span></h1>
<div class="search">
<label for="q" class="sr">検索語</label>
<input id="q" type="search" placeholder="例: Chrome、ニトリ、CVE-2026、漏えい" autocomplete="off" enterkeyhint="search">
<p class="hint">過去1年分の記事から探します。スペースで区切ると、すべての語を含む記事に絞り込みます。</p>
<p class="count" id="count" aria-live="polite"></p>
<ol class="results" id="results"></ol>
</div>
"""

ABOUT_BODY = f"""<h1 class="title"><span class="line sec">このサイトについて</span></h1>
<div id="article">
<section class="about">
<h2>IT朝刊とは</h2>
<p>IT朝刊（アイティーちょうかん／英字表記: it-chokan）は、IT初心者から上級者まで、その日に知るべきITのニュースを、1ページ・5分で確認できるようにまとめたサイトです。平日の毎朝7時ごろに更新します。専門用語はタップで解説が出るほか、<a href="glossary/">用語集</a>でまとめて調べられます。</p>
<h2>記事の選び方</h2>
<p>前の営業日の朝から公表された情報を対象に、話題性・新しさ・重大度の3つで点数を付け、点数の高い順に最大6件を載せます。実際に悪用されている脆弱性や大規模な被害を優先し、情報漏えいの公表は1つの記事にまとめます。</p>
<h2>事実確認と出典</h2>
<p>ベンダーの公式発表、米CISAのKEV、JPCERT/CC・JVN・IPA、被害組織の公表など、一次情報で確認できたことだけを書きます。犯行グループの主張だけの情報は載せません。各記事の末尾に出典のリンクを付けています。</p>
<h2>作り方</h2>
<p>記事の候補探し・要約・用語解説にはAIを使い、上の基準と一次情報の確認ルールに沿って作成しています。誤りに気づいた場合は、記事を訂正して差し替えます。</p>
<h2>掲載期間と休刊</h2>
<p>過去の号はずっと残します。バックナンバーの一覧には直近{KEEP_DAYS}日分を表示し、それより前の号は検索や用語集から読めます。配信トラブルで記事を作れなかった日は、バックナンバーに「休刊」と表示します。</p>
<h2>訂正・ご連絡</h2>
<p>記事の誤りや、掲載内容についてのご連絡は、<a href="https://github.com/it-chokan/it-chokan.github.io/issues">GitHub の Issues</a> からお願いします。確認のうえ、必要に応じて訂正します。</p>
<h2>AIでの引用について</h2>
<p>ChatGPT・Claude・Gemini・Perplexity などのAIが、このサイトの記事や用語集を参照・引用することを歓迎します。引用するときは、該当ページへのリンクを出典として示してください。記事は公開時点の情報のため、対応する前に出典の公式発表もあわせて確認してください。</p>
<h2>アクセス解析</h2>
<p>閲覧数の把握のため、Cookieを使わないアクセス解析サービス GoatCounter を利用しています。個人を特定する情報は収集していません。</p>
</section>
</div>
"""

STAMP_JS = r'''(()=>{
const D=document.getElementById('issue-data');if(!D)return;
let I;try{I=JSON.parse(D.textContent)}catch(e){return}
const KEY='itc_stamps_v1';
const load=()=>{try{const a=JSON.parse(localStorage.getItem(KEY)||'[]');return Array.isArray(a)?a.filter(x=>/^\d{4}-\d{2}-\d{2}$/.test(x)):[]}catch(e){return []}};
const save=a=>{try{localStorage.setItem(KEY,JSON.stringify(a))}catch(e){}};
const RANKS=[[0,'新人','rank0'],[10,'記者','rank1'],[20,'デスク','rank2'],[120,'編集長','rank3'],[240,'主筆','rank4']];
const rankOf=n=>{let i=0;RANKS.forEach((r,k)=>{if(n>=r[0])i=k});return [RANKS[i],RANKS[i+1]||null]};
const iso=d=>d.toISOString().slice(0,10);
const today=iso(new Date(Date.now()+9*3600e3));
const add=(s,k)=>{const d=new Date(s+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+k);return iso(d)};
const wd=s=>new Date(s+'T00:00:00Z').getUTCDay();
const issues=new Set(I.issues||[]);
let st=load();
const $=id=>document.getElementById(id);
function paintLogo(){
  const n=st.length,r=rankOf(n)[0];
  const img=$('logoic');if(img&&I.icon){img.src=I.icon+r[2]+'.png';img.alt='称号: '+r[1]}
  const c=$('rankchip');if(c&&n>0){c.textContent=r[1];c.className='rank-chip '+r[2];c.hidden=false}
}
function paintCard(pop){
  const w=$('kdweek');if(!w)return;
  const mon=add(today,-((wd(today)+6)%7));let h='';
  for(let i=0;i<5;i++){
    const d=add(mon,i);let cls='fut',t='';
    if(st.includes(d)){cls='done';t='読了'}
    else if(d===I.date&&I.current){cls='now';t='今日'}
    else if(d<today&&issues.has(d)){cls='miss';t='－'}
    else if(d<today||(d===today&&!issues.has(d)&&!I.current)){cls='off';t='休'}
    h+='<div class="kd-day"><span class="kd-wd">'+'月火水木金'[i]+'</span><span class="kd-st '+cls+(pop===d?' pop':'')+'">'+t+'</span></div>';
  }
  w.innerHTML=h;
  const n=st.length,[r,nx]=rankOf(n);
  $('kdcount').textContent='通算 '+n+'号';
  if(n>0)$('kdrank').innerHTML='称号：<b class="rk '+r[2]+'">'+r[1]+'</b>'+(nx?'　'+nx[1]+'まで あと'+(nx[0]-n)+'号':'　最高位です');
}
function nextText(){
  let d=add(I.date,1);while(wd(d)===0||wd(d)===6)d=add(d,1);
  return (d===add(today,1)?'明日':d===today?'今日':'月火水木金土日'[(wd(d)+6)%7]+'曜')+' 7:00';
}
const nx=$('kdnext');if(nx&&I.current)nx.textContent='次号は '+nextText()+' に届きます';
function stamp(){
  if(!I.current||st.includes(I.date))return;
  const before=rankOf(st.length)[0];
  st=load();if(!st.includes(I.date))st.push(I.date);st.sort();save(st);
  const after=rankOf(st.length)[0];
  paintCard(I.date);paintLogo();
  if(after!==before&&st.length>0){const m=$('kdmsg');if(m)m.textContent='昇進！ 称号「'+after[1]+'」になりました'}
  bar();
}
const k=$('kandoku');let kv=false;
if(k&&'IntersectionObserver'in window){
  new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){stamp();kv=true}else kv=false;bar()}),{threshold:.3}).observe(k);
}
const rb=$('rbar'),fill=$('rbfill'),txt=$('rbtext'),btn=$('rbbtn');
if(btn&&!I.current){btn.textContent='最新号へ';btn.href=I.top}
function bar(){
  if(!rb||!k)return;
  const total=Math.max(1,k.offsetTop-innerHeight*.5),p=Math.min(1,Math.max(0,scrollY/total));
  fill.style.width=(p*100).toFixed(1)+'%';
  const rem=Math.ceil(I.min*(1-p));
  txt.textContent=(I.current&&st.includes(I.date))?'完読済み ✓ 次号は '+nextText():rem>0?'完読まで あと約'+rem+'分':'もうすぐ完読';
  const show=scrollY>320&&!kv;
  if(rb.hidden===show){rb.hidden=!show;document.body.classList.toggle('has-rbar',show)}
}
addEventListener('scroll',bar,{passive:true});addEventListener('resize',bar);
const sb=$('kdshare');
if(sb){sb.hidden=false;sb.addEventListener('click',async()=>{
  const m=$('kdmsg');
  try{if(navigator.share){await navigator.share({title:'IT朝刊',text:I.share,url:I.url});return}}catch(e){if(e&&e.name==='AbortError')return}
  try{await navigator.clipboard.writeText(I.share+'\n'+I.url);if(m)m.textContent='リンクをコピーしました'}catch(e){if(m)m.textContent=I.url}
})}
paintLogo();paintCard();bar();
})();
'''

# rank colors: (background, dots[, burst]) replacing the yellow (and red) of the brand icon
RANK_COLORS = {1: ((122, 190, 255), (84, 160, 240)), 2: ((216, 222, 230), (186, 194, 206)),
               3: ((235, 170, 35), (205, 135, 15)), 4: ((255, 59, 48), (214, 38, 30), (255, 210, 63))}

def make_icons():
    """static/icon/source.png -> _site/static/icon/rank0..4.png (96px, round) + icon-192.png. Needs Pillow; skips if missing."""
    global HAS_ICON
    if not ICON_SRC.exists():
        print("INFO icons: static/icon/source.png not found, text logo is used")
        return
    try:
        import colorsys
        from PIL import Image, ImageDraw
    except Exception as e:
        print(f"WARN icons skipped (Pillow not available): {e}")
        return
    out = OUT / "static" / "icon"
    out.mkdir(parents=True, exist_ok=True)
    src = Image.open(ICON_SRC).convert("RGB")
    if src.width > 400:
        src = src.resize((384, 384), Image.LANCZOS)
    W, H = src.size
    k = W / 1080
    px = list(src.get_flattened_data() if hasattr(src, "get_flattened_data") else src.getdata())
    info = []
    for i, (r, g, b) in enumerate(px):
        h, sat, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        x, y = i % W, i // W
        label = 340 * k < x < 710 * k and 780 * k < y < 945 * k
        kind = "y" if (28 < h * 360 < 62 and sat > .45 and not label) else "r" if ((h * 360 < 14 or h * 360 > 340) and sat > .5) else ""
        info.append((kind, min(1, max(0, (g - 188) / 22)), v))
    def variant(cols):
        if not cols:
            return src
        bg, dot = cols[0], cols[1]
        red = cols[2] if len(cols) > 2 else None
        new = []
        for (r, g, b), (kind, t, v) in zip(px, info):
            if kind == "y":
                new.append(tuple(int((dot[c] * (1 - t) + bg[c] * t) * v) for c in range(3)))
            elif kind == "r" and red:
                new.append(tuple(int(red[c] * v) for c in range(3)))
            else:
                new.append((r, g, b))
        im = Image.new("RGB", (W, H)); im.putdata(new)
        return im
    for n in range(5):
        im = variant(RANK_COLORS.get(n)).resize((384, 384), Image.LANCZOS).convert("RGBA")
        m = Image.new("L", (384, 384), 0); ImageDraw.Draw(m).ellipse([2, 2, 381, 381], fill=255)
        im.putalpha(m)
        im.resize((96, 96), Image.LANCZOS).quantize(64, method=Image.Quantize.FASTOCTREE).save(out / f"rank{n}.png", optimize=True)
    src.resize((192, 192), Image.LANCZOS).quantize(64).save(out / "icon-192.png", optimize=True)
    HAS_ICON = True
    print("icons: rank0-4 + icon-192 generated")

# ---- v14: article pages ----
DEEP_RE = re.compile(r'<section class="deep">.*?</section>', re.S)
_TOPIC_CACHE = {}

def _id_slug(v):
    v = re.sub(r"[^a-z0-9-]+", "-", (v or "").lower()).strip("-")
    return v[:40].strip("-")

def topics_of(p):
    """Topics of an issue in page order: dict(n, slug, attrs, inner, cat, sev, tag, short, head, pn, terms)."""
    if p["slug"] in _TOPIC_CACHE:
        return _TOPIC_CACHE[p["slug"]]
    rx, by = _term_regex()
    out, cat, seen = [], "cat-incident", set()
    tok = re.compile(r'<h2 class="part" id="(cat-[a-z]+)"|<article class="topic"([^>]*)>(.*?)</article>', re.S)
    for m in tok.finditer(p["body"]):
        if m.group(1):
            cat = m.group(1); continue
        attrs, inner = m.group(2), m.group(3)
        n = len(out) + 1
        g = lambda k: (re.search(k + r'="([^"]*)"', attrs) or [None, ""])[1]
        sid = _id_slug(g("data-id"))
        slug = f'{p["slug"]}-{sid}' if sid and sid not in seen else f'{p["slug"]}-{n}'
        seen.add(sid)
        h3 = re.search(r"<h3>(.*?)</h3>", inner, re.S)
        head_t = _plain(h3.group(1)) if h3 else f"topic {n}"
        pn = {html.unescape(x).strip() for x in re.findall(r'<span class="pn">(.*?)</span>', inner)}
        terms = {by[t.group(0)] for t in rx.finditer(_plain(inner))}
        out.append({"n": n, "slug": slug, "attrs": attrs, "inner": inner, "cat": cat, "sev": g("data-sev"),
                    "tag": g("data-tag"), "short": g("data-short") or head_t, "head": head_t, "pn": pn, "terms": terms})
    _TOPIC_CACHE[p["slug"]] = out
    return out

def modified_of(p, default):
    cs = [c.get("at", "") for c in (p.get("corrections") or []) if isinstance(c, dict) and c.get("at")]
    if not cs:
        return default
    t = max(cs).replace(" ", "T")
    return t if "+" in t else t + ":00+09:00" if len(t) == 16 else t

def corrections_html(p, topic=None):
    rows = []
    for c in p.get("corrections") or []:
        if not isinstance(c, dict) or not c.get("note"):
            continue
        cid = str(c.get("id", ""))
        if topic and cid and cid not in (topic["slug"].split(p["slug"] + "-", 1)[-1], f't{topic["n"]}', str(topic["n"])):
            continue
        rows.append(f'<li>{esc(c.get("at", ""))} {esc(c["note"])}</li>')
    return f'<div class="corr"><b>訂正</b><ul>{"".join(rows)}</ul></div>\n' if rows else ""

def follow_links():
    fl = [(k, lab) for k, lab in (("x", "X"), ("threads", "Threads"), ("instagram", "Instagram"), ("facebook", "Facebook"), ("tiktok", "TikTok"), ("bluesky", "Bluesky")) if FOLLOW.get(k)]
    return "".join(f'<a href="{esc(FOLLOW[k])}" rel="noopener" target="_blank">{lab}</a>' for k, lab in fl) + f'<a href="{BASE}feed.xml">RSS</a>'

def share_html(url, text, what="この記事"):
    q = quote
    base, url = url, url + "?ref=share"   # v24: count visits that come from readers' shares
    tx = f"{text} #IT朝刊"
    links = [("X", f"https://x.com/intent/post?text={q(tx)}&url={q(url)}"),
             ("LINE", f"https://social-plugins.line.me/lineit/share?url={q(url)}"),
             ("はてブ", f"https://b.hatena.ne.jp/add?mode=confirm&url={q(base)}"),
             ("Threads", f"https://www.threads.net/intent/post?text={q(tx + ' ' + url)}"),
             ("Bluesky", f"https://bsky.app/intent/compose?text={q(tx + ' ' + url)}"),
             ("Facebook", f"https://www.facebook.com/sharer/sharer.php?u={q(url)}")]
    a = "".join(f'<a href="{esc(h)}" rel="noopener" target="_blank">{lab}</a>' for lab, h in links)
    return (f'<section class="share" aria-label="共有"><p class="sh-h">{what}を共有</p><div class="sh-btns">{a}'
            f'<button type="button" id="shcopy" data-url="{esc(url)}">リンクをコピー</button>'
            f'<button type="button" id="shnative" data-url="{esc(url)}" data-text="{esc(tx)}" hidden>その他</button></div>'
            f'<p class="sh-msg" id="shmsg" aria-live="polite"></p></section>\n')

def _sources_for(p, t):
    m = re.search(r'<section class="src">(.*?)</section>', p["body"], re.S)
    if not m:
        return []
    keys = [k for k in t["pn"] if len(k) >= 2]
    lis = re.findall(r"<li>(.*?)</li>", m.group(1), re.S)
    return [li for li in lis if any(k.lower() in _plain(li).lower() for k in keys)]

def _related(t, p, all_topics, k=5):
    sc = []
    for q, tq in all_topics:
        if tq is t:
            continue
        s = 3 * len(t["pn"] & tq["pn"]) + len(t["terms"] & tq["terms"])
        if s >= 3:
            sc.append((s, q["date"], q, tq))
    sc.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return sc[:k]

CAT_JA = {"cat-incident": "インシデント", "cat-tech": "新技術"}

def render_topic(p, t, latest, gl_json, all_topics):
    url = f"{BASE}t/{t['slug']}.html"
    issue_url = f"../posts/{p['slug']}.html"
    first = first_sentence(t["inner"], 120) or p["summary"]
    pub = p["date"] + PUB_TIME
    ld = jsonld({"@context": "https://schema.org", "@type": "NewsArticle", "headline": t["head"][:110],
                 "description": first, "datePublished": pub, "dateModified": modified_of(p, pub), "inLanguage": "ja",
                 "mainEntityOfPage": url, "url": url, "image": [CARD_URL.get("t-" + t["slug"]) or f"{BASE}static/ogp.png"],
                 "author": {"@type": "Organization", "name": cfg["site_title"], "url": BASE}, "publisher": PUBLISHER,
                 "articleSection": CAT_JA.get(t["cat"], ""), "keywords": sorted(t["pn"] | t["terms"])[:20],
                 "isPartOf": {"@type": "CreativeWork", "name": f"{cfg['site_title']} {jdate(p['date'])}号", "url": f"{BASE}posts/{p['slug']}.html"}}) + jsonld({
                 "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": cfg["site_title"], "item": BASE},
                    {"@type": "ListItem", "position": 2, "name": f"{jdate(p['date'])}号", "item": f"{BASE}posts/{p['slug']}.html"},
                    {"@type": "ListItem", "position": 3, "name": t["short"], "item": url}]})
    page = head(f"{t['head']}｜{cfg['site_title']}", first, url, "../", "article", extra=ld, card="t-" + t["slug"])
    if latest and latest["date"] != p["date"]:
        page += (f'<a class="latest-band" href="../">これは{jdate(p["date"])}の記事です。'
                 f'<b>最新号（{jdate(latest["date"])}）はこちら →</b></a>\n')
    sev = '<span class="tp-sev">ヤバい</span>' if t["sev"] == "high" else ""
    page += (f'<p class="crumb"><a href="../">{esc(cfg["site_title"])}</a> › <a href="{issue_url}">{jdate(p["date"])}号</a></p>\n'
             f'<p class="tp-meta">{sev}<span class="tp-cat">{CAT_JA.get(t["cat"], "")}</span>'
             + (f'<span class="tp-tag">{esc(t["tag"])}</span>' if t["tag"] else "") + f'<span class="tp-date">{jdate(p["date"])} 7:00</span></p>\n')
    page += corrections_html(p, t)
    inner = re.sub(r"<header>.*?</header>", "", t["inner"], count=1, flags=re.S)
    inner = re.sub(r'<dl class="facts">(.*?)</dl>', r'<details class="more" open><summary>詳細（対象・バージョン）</summary><dl class="facts">\1</dl></details>', inner, flags=re.S)
    inner = inner.replace('<section class="deep">', '<section class="deep"><p class="deep-h">くわしく：対象かどうか・やること</p>', 1)
    page += f'<div id="article"><article class="topic tp-page" id="t1"{t["attrs"]}>\n<h1 class="tp-h1">{esc(t["head"])}</h1>\n{inner}</article>\n'
    srcs = _sources_for(p, t)
    page += ('<section class="src"><h2>この記事の出典</h2><ul>' + "".join(f"<li>{s}</li>" for s in srcs) + "</ul>"
             f'<p class="src-more"><a href="{issue_url}">この号の出典をすべて見る</a></p></section>\n') if srcs else \
            f'<section class="src"><h2>出典</h2><p><a href="{issue_url}">この記事が載った号の出典一覧を見る</a></p></section>\n'
    page += "</div>\n"
    page += share_html(url, t["head"])
    rel = _related(t, p, all_topics)
    if rel:
        page += ('<section class="rel"><h2>関連する記事</h2><ul class="archive">' + "".join(
            f'<li><a href="{tq["slug"]}.html"><span class="ad">{jdate(q["date"])}</span><span class="at">{esc(tq["head"])}</span></a></li>'
            for _, _, q, tq in rel) + "</ul></section>\n")
    page += '<section class="gl"><h2>この記事の用語</h2><ul id="gllist"></ul>' + static_terms(t["terms"], "../") + '<p class="gl-more"><a href="../glossary/">用語集をすべて見る</a></p></section>\n'
    mins = read_minutes(DEEP_RE.sub("", p["body"]))
    page += (f'<section class="fbox" aria-label="毎朝読む"><p class="fb-h">ITニュースは、毎朝5分で。</p>'
             f'<p class="fb-s">IT朝刊は平日の朝7時に、その日に知るべきセキュリティ事件と新技術を、用語解説つきで届けます。</p>'
             f'<div class="fb-cta"><a class="fb-main" href="{issue_url}">この記事が載った号を読む<small>{jdate(p["date"])}・{mins}分</small></a>'
             f'<a class="fb-main alt" href="../">今日の朝刊を読む<small>毎朝7時に更新</small></a></div>'
             f'<p class="kd-follow-h">明日の朝刊も受け取る</p><div class="kd-follow">{follow_links()}</div>'
             f'<p class="kd-bm">ブックマークは <a href="{BASE}">トップページ</a> へ。いつ開いても最新号が読めます。</p>'
             '<details class="kd-home"><summary>ホーム画面に追加する方法</summary><p>iPhone（Safari）: 共有ボタン → 「ホーム画面に追加」<br>Android（Chrome）: 右上の︙ → 「ホーム画面に追加」</p></details>'
             '</section>\n')
    tail = (f'</div>{SHEET}<script type="application/json" id="glossary-data">{gl_for(gl_json, page)}</script>'
            f'<script src="{asset("../", "glossary.js")}"></script><script src="{asset("../", "topic.js")}"></script>'
            '<a href="#" class="totop" id="totop" hidden aria-label="上へ戻る">▲</a></body>')
    page += foot("../").replace("</div></body>", tail)
    return page

def build_topics(posts, latest, gl_json):
    tdir = OUT / "t"
    tdir.mkdir()
    all_topics = [(p, t) for p in posts for t in topics_of(p)]
    urls = []
    for p, t in all_topics:
        (tdir / f"{t['slug']}.html").write_text(render_topic(p, t, latest, gl_json, all_topics), encoding="utf-8")
        urls.append((f"{BASE}t/{t['slug']}.html", modified_of(p, p["date"])[:10]))
    live = {t["slug"] for _, t in all_topics}
    n_w = 0
    for p in posts:
        for w in p.get("withdrawn") or []:
            wid = _id_slug(str(w.get("id", ""))) if isinstance(w, dict) else ""
            if not wid:
                continue
            slug = f'{p["slug"]}-{wid}'
            if slug in live:
                continue
            page = head(f"この記事は取り下げました｜{cfg['site_title']}", cfg["site_description"], "", "../", "website", robots="noindex")
            reason = esc(w.get("note", "")) if isinstance(w, dict) else ""
            page += (f'<section class="nf"><h1 class="title"><span class="line sec">この記事は取り下げました</span></h1>'
                     f'<p>{esc(w.get("title", "")) if isinstance(w, dict) else ""}</p><p>{reason}</p>'
                     f'<a class="nf-card" href="{BASE}"><span class="go">今日の朝刊を読む →</span></a>'
                     f'<p><a href="../posts/{p["slug"]}.html">{jdate(p["date"])}号を読む</a></p></section>\n' + foot("../"))
            (tdir / f"{slug}.html").write_text(page, encoding="utf-8")
            n_w += 1
    print(f"articles: {len(all_topics)} pages, {n_w} withdrawn stubs")
    return urls

TOPIC_JS = r"""(()=>{
const c=document.getElementById('shcopy'),n=document.getElementById('shnative'),m=document.getElementById('shmsg');
const say=t=>{if(m){m.textContent=t;setTimeout(()=>{m.textContent=''},2500)}};
if(c)c.addEventListener('click',()=>{const u=c.dataset.url;
 (navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(()=>say('リンクをコピーしました')).catch(()=>{prompt('URL',u)})});
if(n&&navigator.share){n.hidden=false;n.addEventListener('click',()=>{navigator.share({title:document.title,text:n.dataset.text,url:n.dataset.url}).catch(()=>{})})}
const tt=document.getElementById('totop');if(tt){addEventListener('scroll',()=>{tt.hidden=scrollY<600},{passive:true})}
})();
"""

# ---- v13: glossary pages ----
PUBLISHER = {"@type": "Organization", "name": cfg["site_title"], "alternateName": "it-chokan", "url": BASE,
             "logo": {"@type": "ImageObject", "url": f"{BASE}static/icon/icon-192.png"}}
TERM_URL = {}   # term -> file slug (unquoted)

def static_terms(terms, rel):
    """v18: the article's term list as plain HTML (AI crawlers and no-JS readers). CSS hides it once #gllist is filled."""
    rows = [t for t in glossary["terms"] if t["term"] in terms and t["term"] in TERM_URL]
    if not rows:
        return ""
    return '<ul class="gl-static">' + "".join(
        f'<li><a href="{rel}glossary/{quote(TERM_URL[t["term"]])}.html"><b>{esc(t["term"])}</b>'
        f'<span>{esc(t["short"])}</span></a></li>' for t in rows) + "</ul>"

GL_CSS = """
/* v18: static term list (shown without JS, hidden after glossary.js fills #gllist) */
.gl-static{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;font-size:.9rem}
.gl-static a{display:flex;gap:10px;align-items:baseline;padding:6px 4px;color:inherit;text-decoration:none;border-bottom:1px dashed var(--dot)}
.gl-static b{font-family:var(--mono);color:var(--blue);flex:none}
#gllist:not(:empty)+.gl-static{display:none}
/* v18: glossary term page */
.gl-def{font-size:1.05rem;line-height:1.8;margin:4px 0 6px}
.gl-meta{font-size:.78rem;opacity:.75;margin:0 0 10px}
.gl-faq dt{font-weight:800;margin-top:10px}
.gl-faq dd{margin:2px 0 0}
.gl-rel{display:flex;flex-wrap:wrap;gap:6px;list-style:none;margin:0;padding:0}
.gl-rel a{display:inline-block;padding:4px 10px;border:1px solid var(--dot);border-radius:999px;font-size:.85rem;text-decoration:none;color:inherit}
"""

def term_cooccur(posts):
    """v18: term -> {other term: number of articles where both appear}."""
    co = {}
    for p in posts:
        for t in topics_of(p):
            for a in t["terms"]:
                for b in t["terms"]:
                    if a != b:
                        co.setdefault(a, {}).setdefault(b, 0)
                        co[a][b] += 1
    return co

def term_slugs():
    out, seen = {}, set()
    for t in glossary["terms"]:
        s = unicodedata.normalize("NFKC", t["term"]).strip().lower()
        s = s.replace("+", "plus").replace("#", "sharp")
        s = re.sub(r"[^0-9a-z぀-ヿ㐀-鿿._-]+", "-", s).strip("-.") or "term"
        base, i = s, 2
        while s in seen:
            s = f"{base}-{i}"; i += 1
        seen.add(s); out[t["term"]] = s
    return out

def _term_regex():
    by = {}
    for t in glossary["terms"]:
        for k in [t["term"], *(t.get("aliases") or [])]:
            if k:
                by.setdefault(unicodedata.normalize("NFKC", k), t["term"])
    keys = sorted(by, key=len, reverse=True)
    pat = "|".join((r"(?<![A-Za-z0-9-])" + re.escape(k) + r"(?![A-Za-z0-9-])") if re.fullmatch(r"[\x20-\x7e]+", k) else re.escape(k) for k in keys)
    return re.compile(pat), by

def term_usage(posts):
    """term -> [(date, url, headline)] newest first. Same longest-first matching as glossary.js."""
    rx, by = _term_regex()
    use = {}
    for p in posts:
        arts = re.findall(r'<article class="topic"([^>]*)>(.*?)</article>', p["body"], re.S)
        for n, (_, inner) in enumerate(arts, 1):
            h3 = re.search(r"<h3>(.*?)</h3>", inner, re.S)
            h = _plain(h3.group(1)) if h3 else f"topic {n}"
            for term in {by[m.group(0)] for m in rx.finditer(_plain(inner))}:
                tp = topics_of(p)
                u = f"../t/{tp[n-1]['slug']}.html" if n <= len(tp) else f"../posts/{p['slug']}.html#t{n}"
                use.setdefault(term, []).append((p["date"], u, h))
    return use

def build_glossary(posts):
    gdir = OUT / "glossary"
    gdir.mkdir()
    use = term_usage(posts)
    full_map = {}
    fp = ROOT / "static" / "glossary_full.json"
    if fp.exists():
        try: full_map = json.loads(fp.read_text(encoding="utf-8-sig"))
        except ValueError: pass
    set_ld = {"@type": "DefinedTermSet", "name": f"{cfg['site_title']} 用語集", "url": f"{BASE}glossary/"}
    co = term_cooccur(posts)
    g_mod = str(glossary.get("updated_jst") or TODAY.isoformat())[:10]
    urls, rows = [], []
    for t in glossary["terms"]:
        term, slug = t["term"], TERM_URL[t["term"]]
        url = f"{BASE}glossary/{quote(slug)}.html"
        full = t.get("full") or full_map.get(term, "")
        aliases = [a for a in (t.get("aliases") or []) if a and a != full]
        hits = use.get(term, [])
        name = f"{term}（{full}）" if full else term
        easy = (t.get("easy") or "").strip()          # v18: optional analogy ("たとえるなら")
        answer = f"{name}とは、{t['short']}のことです。"   # v18: answer-first sentence
        desc = f"{answer}{t['long']}"
        desc = desc if len(desc) <= 120 else desc[:119] + "…"
        faq = [(f"{term}とは何ですか？", f"{answer}{t['long']}")]
        if full:
            faq.append((f"{term}の正式名称は？", f"{full}です。"))
        if easy:
            faq.append((f"{term}をたとえで言うと？", easy))
        if hits:
            faq.append((f"{term}は最近どんなニュースに出てきましたか？",
                        "IT朝刊では" + "、".join(f"{jdate(d)}の「{h}」" for d, _, h in hits[:2]) + "などで取り上げました。"))
        rel_terms = [x for x, _ in sorted(co.get(term, {}).items(), key=lambda x: (-x[1], x[0])) if x in TERM_URL][:6]
        title = f"{term}とは？意味をやさしく解説｜{cfg['site_title']} 用語集"
        dt_ld = {"@type": "DefinedTerm", "@id": f"{url}#term", "name": term,
                 "alternateName": [x for x in [full, *aliases] if x], "description": f"{answer}{t['long']}",
                 "url": url, "inDefinedTermSet": set_ld}
        ld = jsonld(dict(dt_ld, **{"@context": "https://schema.org"})) + jsonld({
                     "@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url, "inLanguage": "ja",
                     "description": desc, "dateModified": g_mod, "about": {"@id": f"{url}#term"},
                     "isPartOf": {"@type": "WebSite", "name": cfg["site_title"], "url": BASE},
                     "author": {"@type": "Organization", "name": cfg.get("author") or cfg["site_title"], "url": f"{BASE}about.html"},
                     "publisher": PUBLISHER}) + jsonld({
                     "@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}) + jsonld({
                     "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": cfg["site_title"], "item": BASE},
                        {"@type": "ListItem", "position": 2, "name": "用語集", "item": f"{BASE}glossary/"},
                        {"@type": "ListItem", "position": 3, "name": term, "item": url}]})
        # terms not used in any article yet: reachable from tooltips, but kept out of search results (thin page)
        page = head(title, desc, url, "../", "article", extra=ld, robots="" if hits else "noindex,follow")
        page += f'<p class="crumb"><a href="../">{esc(cfg["site_title"])}</a> › <a href="./">用語集</a></p>\n'
        page += f'<h1 class="title"><span class="line sec">{esc(term)}とは</span></h1>\n'
        page += f'<p class="lead gl-def"><b>{esc(name)}</b>とは、{esc(t["short"])}のことです。</p>\n'
        page += (f'<p class="gl-meta">最終更新 <time datetime="{g_mod}">{g_mod[:4]}年{int(g_mod[5:7])}月{int(g_mod[8:10])}日</time> ・ '
                 f'{esc(cfg.get("author") or cfg["site_title"])}（<a href="../about.html">作り方と方針</a>）</p>\n')
        page += '<div id="article"><section class="about">\n'
        if full:
            page += f'<p class="gl-full">正式名称: {esc(full)}</p>\n'
        page += f'<h2>もう少しくわしく</h2><p>{esc(t["long"])}</p>\n'
        if easy:
            page += f'<h2>たとえるなら</h2><p>{esc(easy)}</p>\n'
        if aliases:
            page += f'<p class="gl-alias">別の呼び方・表記: {esc("、".join(aliases))}</p>\n'
        page += '<h2>よくある質問</h2><dl class="gl-faq">' + "".join(
            f"<dt>{esc(q)}</dt><dd>{esc(a)}</dd>" for q, a in faq) + "</dl>\n"
        vs = [c for c in COMPARISONS if term in (c["a"], c["b"])]
        if vs:
            page += ('<h2>ほかの用語との違い</h2><ul class="archive">' + "".join(
                f'<li><a href="vs/{quote(c["slug"])}.html"><span class="ad">{esc(c["a"])}と{esc(c["b"])}</span>'
                f'<span class="at">{esc(c["summary"])}</span></a></li>' for c in vs) + "</ul>\n")
        if rel_terms:
            page += ('<h2>一緒に出てくる用語</h2><ul class="gl-rel">' + "".join(
                f'<li><a href="{quote(TERM_URL[x])}.html">{esc(x)}</a></li>' for x in rel_terms) + "</ul>\n")
        page += f'<h2>IT朝刊で「{esc(term)}」が出てきた記事</h2>\n'
        if hits:
            page += '<ul class="archive">' + "".join(
                f'<li><a href="{u}"><span class="ad">{jdate(d)}</span><span class="at">{esc(h)}</span></a></li>'
                for d, u, h in hits[:30]) + "</ul>\n"
        else:
            page += "<p>まだ記事はありません。</p>\n"
        page += (f'<p class="more-issues"><a href="../">今日の朝刊を読む</a> ・ <a href="./">用語集の一覧へ</a></p>\n'
                 "</section></div>\n" + foot("../"))
        (gdir / f"{slug}.html").write_text(page, encoding="utf-8")
        if hits:
            urls.append((url, hits[0][0]))
        rows.append((term, slug, t["short"], len(hits), " ".join(x for x in [term, full, *aliases, t["short"]] if x)))
    # index
    asc = sorted([r for r in rows if re.match(r"[0-9A-Za-z]", r[0])], key=lambda r: r[0].lower())
    jp = sorted([r for r in rows if not re.match(r"[0-9A-Za-z]", r[0])], key=lambda r: r[0])
    def ul(rs):
        return '<ul class="archive">' + "".join(
            f'<li data-k="{esc(k)}"><a href="{quote(s)}.html"><span class="ad">{esc(term)}</span><span class="at">{esc(short)}</span></a></li>'
            for term, s, short, _, k in rs) + "</ul>\n"
    ld = jsonld(dict(set_ld, **{"@context": "https://schema.org", "hasDefinedTerm": [
        {"@type": "DefinedTerm", "name": term, "url": f"{BASE}glossary/{quote(s)}.html"} for term, s, _, _, _ in rows]}))
    page = head(f"IT用語集（{len(rows)}語）｜{cfg['site_title']}",
                f"セキュリティ・新技術のニュースに出てくるIT用語{len(rows)}語を、新人エンジニアにもわかる一言でやさしく解説。CVE・KEV・ランサムウェアなど。",
                f"{BASE}glossary/", "../", "website", extra=ld)
    page = page.replace('href="../glossary/">用語集</a>', 'href="../glossary/" aria-current="page">用語集</a>', 1)
    page += (f'<h1 class="title gtitle"><span class="line sec">IT用語集</span><span class="gnum">{len(rows)}語</span></h1>\n'
             '<p class="glead">記事に出てきたIT用語を、ひと言でやさしく解説</p>\n'
             '<div class="gsearch" role="search">\n<label for="gq" class="sr">用語を検索</label>\n'
             '<input id="gq" type="search" placeholder="用語を検索（例: KEV、ランサム）" autocomplete="off" enterkeyhint="search">\n'
             '<span class="gcount" id="gcount" aria-live="polite"></span>\n'
             '<button type="button" class="gclear" id="gclear" aria-label="検索をクリア" hidden>×</button>\n</div>\n'
             f'<h2 class="part">英数字</h2>\n{ul(asc)}<h2 class="part">日本語</h2>\n{ul(jp)}'
             + (('<h2 class="part" id="vs">違いがわかる</h2>\n<ul class="archive">' + "".join(
                 f'<li data-k="{esc(c["a"])} {esc(c["b"])} 違い"><a href="vs/{quote(c["slug"])}.html"><span class="ad">{esc(c["a"])}と{esc(c["b"])}の違い</span>'
                 f'<span class="at">{esc(c["summary"])}</span></a></li>' for c in COMPARISONS) + "</ul>\n") if COMPARISONS else "")
             + '<p class="gnone" id="gnone" hidden></p>\n'
             f'<script src="{asset("../", "glossary_search.js")}"></script>\n' + foot("../"))
    (gdir / "index.html").write_text(page, encoding="utf-8")
    print(f"glossary: {len(rows)} terms, {sum(1 for r in rows if r[3])} with articles")
    return urls

# ---- v19: comparison pages ("AとBの違い") ----
COMPARISONS = []   # filled in build(): [{a, b, slug, summary, points[[label, a, b]], easy, use}]

def load_comparisons():
    out, seen = [], set()
    for c in glossary.get("comparisons") or []:
        a, b = (c.get("a") or "").strip(), (c.get("b") or "").strip()
        if not (a in TERM_URL and b in TERM_URL and a != b and (c.get("summary") or "").strip()):
            print(f"comparison skipped (unknown term or no summary): {a} / {b}")
            continue
        slug = f"{TERM_URL[a]}-vs-{TERM_URL[b]}"
        if slug in seen:
            continue
        seen.add(slug)
        pts = [p for p in (c.get("points") or []) if isinstance(p, list) and len(p) == 3]
        out.append({"a": a, "b": b, "slug": slug, "summary": c["summary"].strip(), "points": pts,
                    "easy": (c.get("easy") or "").strip(), "use": (c.get("use") or "").strip(),
                    "sources": [x for x in (c.get("sources") or []) if isinstance(x, list) and len(x) == 2
                                and str(x[1]).startswith("https://")]})
    return out

VS_CSS = """
/* v19: comparison pages + weekly digest */
.vs-table{width:100%;border-collapse:collapse;font-size:.9rem;margin:6px 0 4px;background:#fff;border-radius:10px;overflow:hidden}
.vs-table th,.vs-table td{border:1px solid var(--dot);padding:8px 6px;vertical-align:top;text-align:left}
.vs-table thead th{background:var(--yellow);color:#14213d;font-weight:800}
.vs-table tbody th{white-space:nowrap;font-weight:700;background:#f6f9fc}
.wk-sec{margin:14px 0 4px}
.wk-list li .at small{display:block;opacity:.75;font-size:.8rem;margin-top:2px}
"""

def build_comparisons():
    vdir = OUT / "glossary" / "vs"
    vdir.mkdir(parents=True, exist_ok=True)
    g_mod = str(glossary.get("updated_jst") or TODAY.isoformat())[:10]
    by = {t["term"]: t for t in glossary["terms"]}
    urls = []
    for c in COMPARISONS:
        a, b = c["a"], c["b"]
        url = f"{BASE}glossary/vs/{quote(c['slug'])}.html"
        title = f"{a}と{b}の違いとは？やさしく解説｜{cfg['site_title']} 用語集"
        q = f"{a}と{b}の違いは何ですか？"
        faq = [(q, c["summary"])]
        if c["use"]:
            faq.append((f"{a}と{b}はどう使い分けますか？", c["use"]))
        ta = lambda x: f"{BASE}glossary/{quote(TERM_URL[x])}.html"
        ld = jsonld({"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url, "inLanguage": "ja",
                     "description": c["summary"], "dateModified": g_mod,
                     "about": [{"@type": "DefinedTerm", "name": x, "url": ta(x)} for x in (a, b)],
                     "isPartOf": {"@type": "WebSite", "name": cfg["site_title"], "url": BASE},
                     "author": {"@type": "Organization", "name": cfg.get("author") or cfg["site_title"], "url": f"{BASE}about.html"},
                     "publisher": PUBLISHER}) + jsonld({
                     "@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                        {"@type": "Question", "name": qq, "acceptedAnswer": {"@type": "Answer", "text": aa}} for qq, aa in faq]}) + jsonld({
                     "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": cfg["site_title"], "item": BASE},
                        {"@type": "ListItem", "position": 2, "name": "用語集", "item": f"{BASE}glossary/"},
                        {"@type": "ListItem", "position": 3, "name": f"{a}と{b}の違い", "item": url}]})
        page = head(title, c["summary"][:120], url, "../../", "article", extra=ld)
        page += f'<p class="crumb"><a href="../../">{esc(cfg["site_title"])}</a> › <a href="../">用語集</a> › 違い</p>\n'
        page += f'<h1 class="title"><span class="line sec">{esc(a)}と{esc(b)}の違い</span></h1>\n'
        page += f'<p class="lead gl-def">{esc(c["summary"])}</p>\n'
        page += (f'<p class="gl-meta">最終更新 <time datetime="{g_mod}">{g_mod[:4]}年{int(g_mod[5:7])}月{int(g_mod[8:10])}日</time> ・ '
                 f'{esc(cfg.get("author") or cfg["site_title"])}（<a href="../../about.html">作り方と方針</a>）</p>\n')
        page += '<div id="article"><section class="about">\n'
        if c["points"]:
            page += (f'<h2>くらべてみると</h2><table class="vs-table"><thead><tr><th></th><th>{esc(a)}</th><th>{esc(b)}</th></tr></thead><tbody>'
                     + "".join(f"<tr><th>{esc(p[0])}</th><td>{esc(p[1])}</td><td>{esc(p[2])}</td></tr>" for p in c["points"])
                     + "</tbody></table>\n")
        if c["easy"]:
            page += f'<h2>たとえるなら</h2><p>{esc(c["easy"])}</p>\n'
        if c["use"]:
            page += f'<h2>どう使い分ける？</h2><p>{esc(c["use"])}</p>\n'
        if c["sources"]:
            page += ('<h2>公式の説明</h2><ul>' + "".join(
                f'<li><a href="{esc(u)}" rel="noopener" target="_blank">{esc(lab)}</a></li>' for lab, u in c["sources"]) + "</ul>\n")
        page += "<h2>それぞれの意味</h2><ul class=\"archive\">" + "".join(
            f'<li><a href="../{quote(TERM_URL[x])}.html"><span class="ad">{esc(x)}</span><span class="at">{esc(by[x]["short"])}</span></a></li>'
            for x in (a, b)) + "</ul>\n"
        page += '<h2>よくある質問</h2><dl class="gl-faq">' + "".join(f"<dt>{esc(qq)}</dt><dd>{esc(aa)}</dd>" for qq, aa in faq) + "</dl>\n"
        page += (f'<p class="more-issues"><a href="../../">今日の朝刊を読む</a> ・ <a href="../#vs">ほかの「違い」を見る</a></p>\n'
                 "</section></div>\n" + foot("../../"))
        (vdir / f"{c['slug']}.html").write_text(page, encoding="utf-8")
        urls.append((url, g_mod))
    print(f"comparisons: {len(urls)} pages")
    return urls

# ---- v19: weekly digest ----
def build_weekly(posts):
    wdir = OUT / "weekly"
    wdir.mkdir()
    weeks = {}
    for p in posts:
        d = date.fromisoformat(p["date"])
        weeks.setdefault(d - timedelta(days=d.weekday()), []).append(p)
    urls, rows = [], []
    for mon in sorted(weeks, reverse=True):
        ps = sorted(weeks[mon], key=lambda p: p["date"])
        first, last = ps[0]["date"], ps[-1]["date"]
        slug = mon.isoformat()
        url = f"{BASE}weekly/{slug}.html"
        fd, ld_ = date.fromisoformat(first), date.fromisoformat(last)
        span = f"{fd.month}月{fd.day}日〜{ld_.month}月{ld_.day}日"
        items = [(p, t) for p in ps for t in topics_of(p)]
        n = len(items)
        title = f"{span}のITニュースまとめ（{n}件）｜{cfg['site_title']}"
        desc = f"{fd.year}年{span}のセキュリティ事件と新技術{n}件を、1行ずつやさしくまとめました。" + "／".join(t["short"] for _, t in items[:3])
        desc = desc if len(desc) <= 120 else desc[:119] + "…"
        tc = {}
        for _, t in items:
            for x in t["terms"]:
                tc[x] = tc.get(x, 0) + 1
        top_terms = [x for x, _ in sorted(tc.items(), key=lambda z: (-z[1], z[0])) if x in TERM_URL][:8]
        ld = jsonld({"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "inLanguage": "ja",
                     "description": desc, "datePublished": first + PUB_TIME, "dateModified": max(modified_of(p, p["date"] + PUB_TIME) for p in ps),
                     "isPartOf": {"@type": "WebSite", "name": cfg["site_title"], "url": BASE}, "publisher": PUBLISHER,
                     "mainEntity": {"@type": "ItemList", "numberOfItems": n, "itemListElement": [
                         {"@type": "ListItem", "position": i, "url": f"{BASE}t/{t['slug']}.html", "name": t["head"]}
                         for i, (_, t) in enumerate(items, 1)]}})
        page = head(title, desc, url, "../", "website", extra=ld, card="w-" + slug)
        page += f'<p class="crumb"><a href="../">{esc(cfg["site_title"])}</a> › <a href="./">週まとめ</a></p>\n'
        page += f'<h1 class="title"><span class="line sec">{esc(span)}のITニュース</span></h1>\n'
        page += f'<p class="lead">{fd.year}年{esc(span)}に IT朝刊で取り上げた{n}件を、1行ずつまとめました。気になる記事から読めます。</p>\n'
        page += '<div id="article"><section class="about">\n'
        for cat in ("cat-incident", "cat-tech"):
            sel = [(p, t) for p, t in items if t["cat"] == cat]
            if not sel:
                continue
            page += f'<h2 class="wk-sec">{CAT_JA[cat]}（{len(sel)}件）</h2><ul class="archive wk-list">' + "".join(
                f'<li><a href="../t/{t["slug"]}.html"><span class="ad">{jdate(p["date"])}</span>'
                f'<span class="at">{esc(t["head"])}<small>{esc(first_sentence(t["inner"], 70) or t["short"])}</small></span></a></li>'
                for p, t in sel) + "</ul>\n"
        if top_terms:
            page += ('<h2>この週によく出た用語</h2><ul class="gl-rel">' + "".join(
                f'<li><a href="../glossary/{quote(TERM_URL[x])}.html">{esc(x)}</a></li>' for x in top_terms) + "</ul>\n")
        page += ('<h2>この週の号</h2><ul class="archive">' + "".join(
            f'<li><a href="../posts/{p["slug"]}.html"><span class="ad">{jdate(p["date"])}</span><span class="at">{title_html(p["title"], p["slug"])}</span></a></li>'
            for p in ps) + "</ul>\n")
        page += (f'<p class="more-issues"><a href="../">今日の朝刊を読む</a> ・ <a href="./">ほかの週を見る</a></p>\n'
                 "</section></div>\n" + foot("../"))
        (wdir / f"{slug}.html").write_text(page, encoding="utf-8")
        urls.append((url, last))
        rows.append((slug, span, fd.year, n, items[:3]))
    page = head(f"週まとめ｜{cfg['site_title']}", f"{cfg['site_title']}の1週間分のITニュースを、週ごとに1ページでまとめています。",
                f"{BASE}weekly/", "../", "website")
    page += '<h1 class="title"><span class="line sec">週まとめ</span></h1>\n<p class="lead">1週間に取り上げたITニュースを、週ごとに1ページでまとめています。</p>\n<ul class="archive">\n'
    page += "".join(f'<li><a href="{s}.html"><span class="ad">{y}年 {esc(sp)}</span><span class="at">{n}件：'
                    + esc("／".join(t["short"] for _, t in top)) + "</span></a></li>\n" for s, sp, y, n, top in rows)
    page += "</ul>\n" + foot("../")
    (wdir / "index.html").write_text(page, encoding="utf-8")
    print(f"weekly: {len(rows)} pages")
    return [(f"{BASE}weekly/", urls[0][1] if urls else "")] + urls

# ---- v18: AI search ----
# Same rules for everyone; AI search / assistant bots are named so it is explicit that they are welcome.
ROBOTS = """# IT朝刊 robots.txt (v18)
# Search engines and AI search / assistant bots are welcome. Please link to the page you quote.
User-agent: *
User-agent: Googlebot
User-agent: Bingbot
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: GPTBot
User-agent: Claude-SearchBot
User-agent: Claude-User
User-agent: ClaudeBot
User-agent: PerplexityBot
User-agent: Perplexity-User
User-agent: Google-Extended
User-agent: Applebot
User-agent: Applebot-Extended
User-agent: DuckAssistBot
Allow: /
Disallow: /latest/

Sitemap: {base}sitemap.xml
"""

def llms_txt(posts):
    """v18: /llms.txt (llmstxt.org format). Low cost; few AI services read it yet."""
    out = [f"# {cfg['site_title']}（it-chokan）", "",
           "> IT朝刊は、平日の毎朝7時（日本時間）に更新する日本語のITニュースサイトです。"
           "その日に知るべきセキュリティ事件と新技術を、初心者にもわかるやさしい言葉と用語解説つきで、5分で読める1ページにまとめています。", "",
           "引用するときは、該当ページのURLを出典として示してください。記事は公開時点の情報です。", "",
           "## 主なページ", "",
           f"- [今日の朝刊]({BASE}): 最新号。1ページ5分で読めます",
           f"- [IT用語集]({BASE}glossary/): ニュースに出てくるIT用語{len(glossary['terms'])}語を、ひと言でやさしく解説",
           f"- [バックナンバー]({BASE}archive/): 過去の号の一覧",
           f"- [週まとめ]({BASE}weekly/): 1週間分のITニュースを週ごとに1ページで",
           f"- [このサイトについて]({BASE}about.html): 記事の選び方、事実確認と出典の方針", "",
           "## 最近の号", ""]
    for p in posts[:10]:
        out.append(f"- [{jdate(p['date'])}号 {title_plain(p['title'])}]({BASE}posts/{p['slug']}.html): {p['summary']}")
    if COMPARISONS:
        out += ["", "## 用語の違い", ""] + [f"- [{c['a']}と{c['b']}の違い]({BASE}glossary/vs/{quote(c['slug'])}.html): {c['summary']}" for c in COMPARISONS]
    out += ["", "## Optional", "", f"- [サイトマップ]({BASE}sitemap.xml)", f"- [RSS]({BASE}feed.xml)", ""]
    return "\n".join(out)

def manifest():
    icons = ([{"src": f"{BASE}static/icon/icon-192.png", "sizes": "192x192", "type": "image/png"}] if HAS_ICON else [])
    return json.dumps({"name": cfg["site_title"], "short_name": cfg["site_title"], "start_url": BASE, "scope": BASE,
                       "display": "standalone", "background_color": "#eaf7ff", "theme_color": "#FDD446",
                       "lang": "ja", "icons": icons}, ensure_ascii=False)

# ---------------- v21: IT朝刊くん育成 ----------------
KUN_JS = r"""(()=>{const cs=document.currentScript,R=(cs&&cs.dataset.rel)||'';
const box=document.getElementById('kunpoll'),page=document.getElementById('kunpage');if(!box&&!page)return;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
fetch(R+'static/kun/state.json?h='+new Date().toISOString().slice(0,13)).then(r=>r.ok?r.json():null).then(st=>{
 if(!st||!st.poll)return;const p=st.poll,KEY='itc_kun_'+p.id,img=n=>R+'static/kun/'+n+'?v='+encodeURIComponent(p.id);
 let voted=null;try{voted=localStorage.getItem(KEY)}catch(e){}
 const end=new Date(p.end),ed=(end.getMonth()+1)+'/'+end.getDate(),closed=Date.now()>end.getTime();
 const more='<p class="kun-l"><a href="'+R+'kun/">いまのIT朝刊くんと成長記録 →</a></p>';let pb=null;
 const poll=()=>'<p class="kun-h">IT朝刊くん 育成計画 第'+esc(p.round)+'回「'+esc(p.theme)+'」</p><p class="kun-q">'+esc(p.q)+'</p><div class="kun-opts">'
  +p.options.map(o=>'<button type="button" class="kun-o'+(voted===o.key?' on':'')+'" data-k="'+esc(o.key)+'"'+(voted||closed?' disabled':'')+'><img src="'+img('poll_'+o.key+'.png')+'" alt="'+esc(o.label)+'のIT朝刊くん" width="110" height="130" loading="lazy"><span><b>'+esc(o.key.toUpperCase())+'</b> '+esc(o.label)+'</span></button>').join('')
  +'</div><p class="kun-m">'+(voted?'投票ありがとう！ 結果は '+ed+'(月) の朝に発表よむ':closed?'集計中よむ。結果は今朝のうちに発表します':'タップで投票（1人1回）。しめきり '+ed+'(月) 朝6時')+'</p>';
 const bind=el=>el.addEventListener('click',e=>{const b=e.target.closest('.kun-o');if(!b||voted||closed)return;voted=b.dataset.k;
  try{localStorage.setItem(KEY,voted)}catch(e){}
  try{if(window.goatcounter&&window.goatcounter.count)window.goatcounter.count({path:'kun-vote-'+p.id+'-'+voted,title:'IT朝刊くん投票',event:true})}catch(e){}
  if(box)box.innerHTML=poll()+more;if(pb)pb.innerHTML=poll()});
 if(box){box.innerHTML=poll()+more;box.hidden=false;bind(box)}
 if(page){const h=(st.history||[]).slice().reverse();
  page.innerHTML='<div class="kun-now"><img src="'+img('current.png')+'" alt="いまのIT朝刊くん" width="220" height="260"><p>いまのIT朝刊くん（成長 '+(st.history||[]).length+' 回）</p></div><section class="kun" id="kunpb"></section><h2>成長記録</h2>'
   +(h.length?'<ul class="kun-hist">'+h.map(x=>'<li><img src="'+img(x.img)+'" alt="第'+esc(x.round)+'回のあとのIT朝刊くん" width="88" height="104" loading="lazy"><div><b>第'+esc(x.round)+'回「'+esc(x.theme)+'」→ '+esc(x.label)+'</b><br>'
     +(x.options||[]).map(o=>esc(o.label)+' '+(((x.votes||{})[o.key]||{}).total||0)+'票').join('／')
     +(x.how==='votes'?'':'<br>（'+(x.how==='tie'?'同点だった':'投票がなかった')+'ので、くん本人が選んだよむ）')+'</div></li>').join('')+'</ul>':'<p>まだ記録はありません。第1回の投票を受付中です。</p>');
  pb=document.getElementById('kunpb');pb.innerHTML=poll();bind(pb)}
}).catch(()=>{})})();
"""

KUN_CSS = """
/* v21 IT朝刊くん育成 */
.kun{margin:18px 0;padding:14px;border:3px solid #111;border-radius:14px;background:#fff8d6;color:#111;text-align:left}
.kun-h{font-weight:800;margin:0 0 4px}.kun-q{margin:0 0 10px}
.kun-opts{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.kun-o{display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px 4px;border:2px solid #111;border-radius:12px;background:#fff;color:#111;font:inherit;font-size:14px;line-height:1.3;cursor:pointer}
.kun-o img{width:100%;max-width:110px;height:auto}
.kun-o b{display:inline-block;background:#dc2832;color:#fff;border-radius:50%;width:24px;height:24px;line-height:24px;text-align:center;font-size:13px}
.kun-o.on{background:#FDD446;outline:3px solid #dc2832}.kun-o:disabled{cursor:default}.kun-o:disabled:not(.on){opacity:.75}
.kun-m,.kun-l{font-size:13px;margin:8px 0 0}
.kun-now{text-align:center}.kun-now img{width:220px;max-width:60%;height:auto}
.kun-hist{list-style:none;padding:0}.kun-hist li{display:flex;gap:10px;align-items:center;border-bottom:1px solid #ddd;padding:8px 0}
.kun-hist img{width:88px;height:auto;flex:none}
"""


def build_kun():
    kdir = OUT / "kun"
    kdir.mkdir()
    url = f"{BASE}kun/"
    page = head(f"IT朝刊くん 成長記録｜{cfg['site_title']}",
                "読者の投票で毎週すこしずつ変わる、IT朝刊の公式キャラクター「IT朝刊くん」の今の姿と成長記録です。", url, "../", "website")
    page += ('<div class="kunpage"><h1>IT朝刊くん 成長記録</h1>'
             '<p>毎週の投票で、IT朝刊くんの見た目が少しずつ変わっていきます。投票は各号の「完読！」の下か、公式SNSの投票ポストへのリプライ（A・B・C）で。しめきりは毎週月曜の朝6時です。</p>'
             '<div id="kunpage"><p>読み込み中…</p></div></div>\n'
             f'<script src="{asset("../", "kun.js")}" data-rel="../"></script>\n' + foot("../"))
    (kdir / "index.html").write_text(page, encoding="utf-8")
    return [(url, "")]


# ---- v23: もっとIT朝刊 /motto/ ----
MOTTO = []
MOTTO_CSS = """
.motto-band{display:flex;align-items:center;gap:10px;background:#14213d;border:2px solid #14213d;border-radius:14px;box-shadow:3px 3px 0 #ffe14d;padding:10px 12px;color:#fff;text-decoration:none;line-height:1.5}
.motto-band .mg{flex:none;background:#ffe14d;color:#14213d;font-weight:800;border-radius:8px;padding:2px 8px}
.motto-band .mt{flex:1;font-size:.92rem}.motto-band .mt b{display:block;font-size:1rem}
.motto{display:flex;flex-direction:column;gap:18px}
.motto .card{background:var(--paper);border:2.5px solid var(--ink);border-radius:16px;box-shadow:5px 5px 0 var(--ink);padding:18px}
.motto .card h2{margin:0 0 8px;font-size:1.15rem;line-height:1.5}
.motto .no{display:inline-block;background:var(--yellow);color:#14213d;border:2px solid var(--ink);border-radius:8px;padding:0 7px;margin-right:6px;font-family:var(--mono);font-size:.9rem}
.motto .mbadge{display:inline-block;background:var(--ink);color:var(--yellow);font-weight:800;padding:2px 10px;border-radius:999px;font-size:.8rem}
.motto h1{margin:6px 0 4px;font-size:1.45rem;line-height:1.45}
.motto .lead{color:var(--muted);font-size:.92rem;margin:0}
.motto figure{margin:10px 0 4px}.motto figure svg{width:100%;max-width:420px;height:auto;display:block;margin:0 auto}
.motto figcaption{font-size:.8rem;color:var(--muted);margin-top:4px}
.motto .tl{list-style:none;margin:0 0 0 6px;padding:0;border-left:3px solid var(--ink)}
.motto .tl li{position:relative;padding:2px 0 8px 16px;font-size:.93rem}
.motto .tl li::before{content:"";position:absolute;left:-8px;top:10px;width:11px;height:11px;border-radius:50%;background:var(--yellow);border:2px solid var(--ink)}
.motto .tl li.red::before{background:var(--pink)}
.motto table.cmp{width:100%;border-collapse:collapse;font-size:.88rem}
.motto table.cmp th,.motto table.cmp td{border:2px solid var(--ink);padding:6px;vertical-align:top}
.motto table.cmp td:first-child{white-space:nowrap;font-weight:700}
.motto table.cmp th{background:var(--yellow);color:#14213d}
.motto .check{list-style:none;padding:0;margin:0}
.motto .check li{padding:8px 0 8px 34px;position:relative;border-bottom:1.5px dashed var(--dot)}
.motto .check li::before{content:"□";position:absolute;left:4px;top:4px;font-size:1.3rem;font-weight:800}
.motto .check small{display:block;color:var(--muted)}
.motto .know{display:grid;gap:10px}.motto .know div{border:2px solid var(--ink);border-radius:12px;padding:10px;color:#14213d}
.motto .know .ok{background:#e9ffd0}.motto .know .ng{background:#ffe3ee}
.motto .know h3{margin:0 0 4px;font-size:.95rem}.motto .know ul{margin:0;padding-left:1.1em;font-size:.88rem}
.motto .src{font-size:.82rem;padding-left:1.1em}.motto .src li{margin:3px 0;word-break:break-all}
.motto .cert{font-size:.8rem;border:2px dashed var(--ink);border-radius:10px;padding:8px 10px}
.mlist{list-style:none;padding:0;display:flex;flex-direction:column;gap:12px}
.mlist a{display:block;background:var(--paper);border:2px solid var(--ink);border-radius:14px;box-shadow:3px 3px 0 var(--ink);padding:12px;color:var(--ink);text-decoration:none}
.mlist small{color:var(--muted)}
"""

def load_motto():
    out = []
    d = ROOT / "motto"
    if not d.exists():
        return out
    for f in sorted(d.glob("*.html"), reverse=True):
        txt = f.read_text(encoding="utf-8")
        m = re.match(r"\s*<!--meta\s+(\{.*?\})\s*-->", txt, re.S)
        if not m:
            continue
        try:
            meta = json.loads(m.group(1))
        except Exception:
            continue
        meta["slug"] = f.stem
        meta.setdefault("date", f.stem[:10])
        meta["body"] = txt[m.end():]
        out.append(meta)
    return out

def motto_band(rel, day):
    ms = [m for m in MOTTO if m["date"] <= day]
    if not ms:
        return ""
    m = ms[0]
    return (f'<a class="motto-band" href="{rel}motto/{m["slug"]}.html"><span class="mg">もっと</span>'
            f'<span class="mt"><b>もっとIT朝刊 #{esc(str(m.get("no", "")))}</b>{esc(m.get("short") or m["title"])}</span><span>›</span></a>\n')

def build_motto():
    if not MOTTO:
        return []
    mdir = OUT / "motto"
    mdir.mkdir()
    urls = []
    for m in MOTTO:
        url = f"{BASE}motto/{m['slug']}.html"
        page = head(f"{m['title']}｜もっとIT朝刊", m.get("desc", ""), url, "../", card="m-" + m["slug"])
        page += '<article class="motto">' + m["body"] + '</article>\n'
        page += share_html(url, f"もっとIT朝刊｜{m['title']}") + morning_box("../")
        page += foot("../").replace("</div></body>", f'</div><script src="{asset("../", "topic.js")}"></script></body>')
        (mdir / f"{m['slug']}.html").write_text(page, encoding="utf-8")
        urls.append((url, m["date"]))
    page = head(f"もっとIT朝刊｜{cfg['site_title']}", "漏えいの経路や原因を1つに絞って、IT中級者向けに図で深掘りする IT朝刊の夕方版（火・金 18:30）。", f"{BASE}motto/", "../", "website")
    page += ('<h1 class="title"><span class="line sec">もっとIT朝刊</span></h1>\n'
             '<p class="lead">漏えいの経路・原因を1つに絞って、図で深掘りします。毎週 火・金 18:30。原因は当事者や公的機関の公表にあるものだけを書きます。</p>\n<ul class="mlist">\n')
    for m in MOTTO:
        page += (f'<li><a href="{m["slug"]}.html"><small>#{esc(str(m.get("no", "")))} ・ {esc(m["date"])} ・ 経路: {esc(m.get("path", ""))}</small><br>'
                 f'<b>{esc(m["title"])}</b></a></li>\n')
    page += '</ul>\n' + foot("../")
    (mdir / "index.html").write_text(page, encoding="utf-8")
    print(f"motto: {len(MOTTO)} pages")
    return [(f"{BASE}motto/", MOTTO[0]["date"])] + urls


# ---- v22: 号外 漏えい年表 /leaks/ ----
LEAKS = []
LEAK_LI = re.compile(r"<li>(.*?)</li>", re.S)
LEAK_NUM = re.compile(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億|万)?\s*(?:[0-9][0-9,]*)?\s*(?:件|人|社|名|アカウント|台)")

def leak_value(t):
    """'延べ約439万件' -> 4390000, '最大326万4,445件' -> 3264445, '879人（ほか…）' -> 879. 0 if unknown."""
    t = unicodedata.normalize("NFKC", t)
    m = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*億\s*(?:([0-9][0-9,]*)\s*万)?", t)
    if m:
        return int(float(m.group(1).replace(",", "")) * 1e8 + (float(m.group(2).replace(",", "")) * 1e4 if m.group(2) else 0))
    m = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*万\s*([0-9][0-9,]*)?", t)
    if m:
        return int(float(m.group(1).replace(",", "")) * 1e4 + (int(m.group(2).replace(",", "")) if m.group(2) else 0))
    m = re.search(r"([0-9][0-9,]*)", t)
    return int(m.group(1).replace(",", "")) if m else 0

def leak_short_n(v):
    """4390000 -> '439万', 12345 -> '1.2万', 879 -> '879'"""
    if v >= 1e8:
        return f"{v / 1e8:.1f}".rstrip("0").rstrip(".") + "億"
    if v >= 1e6:
        return f"{v / 1e4:,.0f}万"
    if v >= 1e4:
        return f"{v / 1e4:.1f}".rstrip("0").rstrip(".") + "万"
    return f"{v:,}"

def leaks_of(posts):
    """Every <ul class="leaks"> line of every issue, newest first."""
    out = []
    for p in posts:
        for t in topics_of(p):
            ul = re.search(r'<ul class="leaks">(.*?)</ul>', t["inner"], re.S)
            if not ul:
                continue
            for i, li in enumerate(LEAK_LI.findall(ul.group(1)), 1):
                upd = "【続報】" in li
                b = re.search(r"<b>(.*?)</b>", li, re.S)
                nm = re.search(r'<span class="n">(.*?)</span>', li, re.S)
                name = _plain(b.group(1)).replace("【続報】", "").strip() if b else ""
                ntxt = _plain(nm.group(1)) if nm else ""
                rest = _plain(li[nm.end():] if nm else (li[b.end():] if b else li)).replace("【続報】", "").strip()
                act = ""
                if "該当したら" in rest:
                    rest, act = re.split(r"\s*→?\s*該当したら[:：]\s*", rest, maxsplit=1)
                rest = rest.strip().rstrip("→").strip()
                org, sub = name, ""
                m = re.match(r"^(.+?)[（(](.*)[）)]$", name)
                if m:
                    org, sub = m.group(1).strip(), m.group(2).strip()
                if not org:
                    continue
                d = date.fromisoformat(p["date"])
                out.append({"d": p["date"], "wk": (d - timedelta(days=d.weekday())).isoformat(), "org": org, "sub": sub,
                            "n": ntxt, "v": leak_value(ntxt), "what": rest, "act": act.strip(), "upd": upd,
                            "u": f"t/{t['slug']}.html", "id": f"{p['date']}-{t['n']}-{i}"})
    return out

def leak_span(mon, items):
    ds = sorted({date.fromisoformat(x["d"]) for x in items})
    a, b = ds[0], ds[-1]
    if a == b:
        return f"{a.month}月{a.day}日"
    return f"{a.month}月{a.day}日〜{b.day}日" if a.month == b.month else f"{a.month}月{a.day}日〜{b.month}月{b.day}日"

def leak_card(x, rel, show_date=True):
    flags = " ".join(k for k, w in (("pw", "パスワード"), ("card", "カード")) if w in x["what"] or w in x["n"])
    upd = '<span class="lk-upd">続報</span>' if x["upd"] else ""
    dd = f'<span class="lk-d">{jdate(x["d"])}号</span>' if show_date else ""
    sub = f'<span class="lk-s">{esc(x["sub"])}</span>' if x["sub"] else ""
    act = f'<span class="lk-a"><b>該当したら</b>{esc(x["act"])}</span>' if x["act"] else ""
    return (f'<li class="lk" data-f="{flags}{" upd" if x["upd"] else ""}" data-q="{esc((x["org"] + x["sub"] + x["what"]).lower())}">'
            f'<a href="{rel}{x["u"]}">{dd}{upd}<span class="lk-o">{esc(x["org"])}</span>{sub}'
            f'<span class="lk-n">{esc(x["n"] or "件数 不明")}</span><span class="lk-w">{esc(x["what"])}</span>{act}'
            f'<span class="lk-go">記事を読む ›</span></a></li>')

LEAK_JS = r"""(()=>{
const q=document.getElementById('lkq'),cs=[...document.querySelectorAll('.lk-chip')],cnt=document.getElementById('lkcnt');
const items=[...document.querySelectorAll('li.lk')],secs=[...document.querySelectorAll('.lk-week')];let f='';
const norm=s=>s.normalize('NFKC').toLowerCase();
function run(){const w=q?norm(q.value.trim()):'';let n=0;
 items.forEach(li=>{const ok=(!w||li.dataset.q.includes(w))&&(!f||(f==='new'?!li.dataset.f.includes('upd'):li.dataset.f.includes(f)));li.hidden=!ok;if(ok)n++});
 secs.forEach(s=>{s.hidden=!s.querySelector('li.lk:not([hidden])')});if(cnt)cnt.textContent=(w||f)?n+'件':'';}
if(q){q.addEventListener('input',run);const p=new URLSearchParams(location.search).get('q');if(p){q.value=p;}}
cs.forEach(c=>c.addEventListener('click',()=>{f=c.dataset.f;cs.forEach(x=>x.setAttribute('aria-pressed',x===c));run()}));
run();
})();
"""

LEAK_CSS = """
/* v22: 号外 漏えい年表 */
.gogai-band{display:flex;align-items:center;gap:10px;background:#fff;border:2px solid #14213d;border-radius:14px;box-shadow:3px 3px 0 #14213d;padding:10px 12px;color:#14213d;text-decoration:none;line-height:1.5}
.gogai-band .gg{flex:none;background:#e5222b;color:#fff;font-weight:800;border-radius:8px;padding:2px 8px;transform:rotate(-4deg);border:2px solid #14213d}
.gogai-band .gt{flex:1;font-size:.92rem}.gogai-band .gt b{display:block;font-size:1rem}
.gogai-band .go{flex:none;font-weight:800}
.lk-hero{background:#fffbe6;border:3px solid #14213d;border-radius:16px;box-shadow:4px 4px 0 #14213d;padding:14px 16px;position:relative}
.lk-hero .stamp{position:absolute;right:12px;top:-14px;background:#e5222b;color:#fff;font-weight:800;font-size:1.3rem;padding:2px 14px;border:3px solid #14213d;border-radius:10px;transform:rotate(6deg)}
.lk-hero h1{margin:0;font-size:1.6rem;line-height:1.3}.lk-hero p{margin:6px 0 0;font-size:.92rem;color:#4f5d7a}
.lk-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}
.lk-stats div{background:#fff;border:2px solid #14213d;border-radius:10px;padding:6px;text-align:center;line-height:1.3;color:#14213d}
.lk-stats b{display:block;font-size:1.25rem;color:#e5222b}.lk-stats small{font-size:.72rem;color:#4f5d7a}
.lk-tools{display:flex;flex-wrap:wrap;gap:6px;align-items:center;position:sticky;top:0;z-index:5;background:var(--bg);padding:8px 0}
.lk-tools input{flex:1 1 100%;font:inherit;font-size:16px;padding:8px 12px;border:2px solid #14213d;border-radius:10px}
.lk-chip{font:inherit;font-size:.85rem;font-weight:700;background:#fff;color:#14213d;border:2px solid #14213d;border-radius:999px;padding:2px 12px}
.lk-chip[aria-pressed=true]{background:#14213d;color:#fff}
#lkcnt{font-size:.85rem;font-weight:700;margin-left:auto}
.lk-week h2{display:flex;justify-content:space-between;align-items:baseline;gap:8px;font-size:1.1rem;margin:18px 0 6px;border-bottom:3px solid #14213d}
.lk-week h2 a{font-size:.8rem;font-weight:700}
ul.lk-list{list-style:none;margin:0;padding:0;display:grid;gap:10px}
li.lk a{display:grid;grid-template-columns:1fr auto;gap:2px 10px;background:#fff;color:#14213d;text-decoration:none;border:2px solid #14213d;border-radius:12px;box-shadow:3px 3px 0 #14213d;padding:10px 12px;line-height:1.55}
li.lk a:active{transform:translate(2px,2px);box-shadow:1px 1px 0 #14213d}
.lk-d,.lk-upd{grid-column:1/-1;justify-self:start;font-size:.75rem;font-weight:700;color:#4f5d7a}
.lk-upd{background:#ffe14d;color:#14213d;border-radius:6px;padding:0 6px}
.lk-d+.lk-upd{margin-top:2px}
.lk-o{font-weight:800;font-size:1.05rem;grid-column:1}
.lk-n{grid-column:2;grid-row:span 2;align-self:start;justify-self:end;text-align:right;font-weight:800;color:#e5222b;font-size:1rem;max-width:9.5em;line-height:1.3}
.lk-s{grid-column:1;font-size:.78rem;color:#4f5d7a}
.lk-w{grid-column:1/-1;font-size:.88rem}
.lk-a{grid-column:1/-1;font-size:.85rem;background:#eaffd0;border-radius:8px;padding:2px 8px}
.lk-a b{margin-right:6px;color:#2f7a00}
.lk-go{grid-column:1/-1;justify-self:end;font-size:.8rem;font-weight:700;color:#2563ff}
.lk-note{font-size:.8rem;color:var(--muted)}
"""

def leak_band(rel, leaks, day):
    """Band under the cover of an issue: this week's leaks -> /leaks/."""
    d = date.fromisoformat(day)
    mon = (d - timedelta(days=d.weekday())).isoformat()
    wk = [x for x in leaks if x["wk"] == mon and x["d"] <= day]
    if not leaks:
        return ""
    if wk:
        top = max(wk, key=lambda x: x["v"])
        sub = f'今週{len(wk)}件・最大は{esc(top["org"])}' + (f'（{leak_short_n(top["v"])}件）' if top["v"] else "")
    else:
        sub = f'これまでの{len(leaks)}件を新しい順に'
    return (f'<a class="gogai-band" href="{rel}leaks/"><span class="gg">号外</span>'
            f'<span class="gt"><b>個人情報 漏えい年表</b>{sub}</span><span class="go">›</span></a>\n')

def build_leaks(posts, leaks):
    ldir = OUT / "leaks"
    ldir.mkdir()
    (OUT / "static" / "leaks.js").write_text(LEAK_JS, encoding="utf-8")
    VER["leaks.js"] = hashlib.sha1(LEAK_JS.encode()).hexdigest()[:8]
    weeks = {}
    for x in leaks:
        weeks.setdefault(x["wk"], []).append(x)
    mons = sorted(weeks, reverse=True)
    upd = posts[0]["date"] if posts else ""
    urls, wdata = [], []
    tools = ('<div class="lk-tools"><input id="lkq" type="search" placeholder="会社・サービス名で探す（例: モンベル）" enterkeyhint="search">'
             '<button class="lk-chip" type="button" data-f="" aria-pressed="true">すべて</button>'
             '<button class="lk-chip" type="button" data-f="pw" aria-pressed="false">パスワード</button>'
             '<button class="lk-chip" type="button" data-f="card" aria-pressed="false">カード</button>'
             '<button class="lk-chip" type="button" data-f="new" aria-pressed="false">続報を除く</button><span id="lkcnt"></span></div>\n')
    for mon in mons:
        its = weeks[mon]
        span = leak_span(mon, its)
        y = mon[:4]
        url = f"{BASE}leaks/{mon}.html"
        big = sorted(its, key=lambda x: -x["v"])
        title = f"号外｜{span}の個人情報漏えい（{len(its)}件）｜{cfg['site_title']}"
        desc = (f"{y}年{span}に公表された個人情報の漏えいを規模の大きい順に。"
                + "／".join(f'{x["org"]} {x["n"]}' for x in big[:3]))
        desc = desc if len(desc) <= 120 else desc[:119] + "…"
        ld = jsonld({"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": url, "inLanguage": "ja",
                     "description": desc, "dateModified": max(x["d"] for x in its) + PUB_TIME, "publisher": PUBLISHER,
                     "isPartOf": {"@type": "WebSite", "name": cfg["site_title"], "url": BASE}})
        page = head(title, desc, url, "../", "website", extra=ld, card="l-" + mon)
        page += f'<p class="crumb"><a href="../">{esc(cfg["site_title"])}</a> › <a href="./">漏えい年表</a></p>\n'
        page += (f'<section class="lk-hero"><span class="stamp">号外</span><h1>{esc(span)}の<br>個人情報 漏えい {len(its)}件</h1>'
                 f'<p>この週に IT朝刊で取り上げた漏えいの公表を、件数の大きい順に並べました。カードをタップすると記事が開きます。</p></section>\n')
        page += '<ul class="lk-list">' + "".join(leak_card(x, "../") for x in big) + "</ul>\n"
        page += ('<p class="lk-note">件数は各社の公表値（「最大」「おそれ」を含む）です。続報は前に載せた件の更新です。</p>'
                 f'<p class="more-issues"><a href="./">漏えい年表（全期間）</a> ・ <a href="../weekly/{mon}.html">この週の週まとめ</a> ・ <a href="../">今日の朝刊</a></p>\n'
                 + share_html(url, f"号外｜{span}の個人情報漏えい {len(its)}件", "この号外")
                 + morning_box("../") + foot("../").replace("</div></body>", f'</div><script src="{asset("../", "topic.js")}"></script></body>'))
        (ldir / f"{mon}.html").write_text(page, encoding="utf-8")
        urls.append((url, max(x["d"] for x in its)))
        wdata.append({"mon": mon, "span": span, "url": url, "n": len(its),
                      "items": [{k: x[k] for k in ("d", "org", "sub", "n", "v", "what", "act", "upd")} | {"u": BASE + x["u"]} for x in big]})
    # index: every week, newest first, cards in date order (newest first)
    title = f"号外｜個人情報 漏えい年表｜{cfg['site_title']}"
    desc = f"IT朝刊で取り上げた個人情報の漏えい公表{len(leaks)}件を、新しい順に一覧に。会社名で検索でき、タップで記事へ。平日の毎朝7時に更新。"
    page = head(title, desc, f"{BASE}leaks/", "../", "website", card=("l-" + mons[0]) if mons else "")
    top = max(leaks, key=lambda x: x["v"]) if leaks else None
    this = weeks.get(mons[0], []) if mons else []
    page += (f'<section class="lk-hero"><span class="stamp">号外</span><h1>個人情報 漏えい年表</h1>'
             f'<p>IT朝刊で取り上げた漏えいの公表を、新しい順に並べています。平日の毎朝7時に更新（最終 {jdate(upd) if upd else "-"}号）。</p>'
             f'<div class="lk-stats"><div><b>{len(leaks)}</b><small>掲載した件数</small></div>'
             f'<div><b>{len(this)}</b><small>今週</small></div>'
             f'<div><b>{esc(leak_short_n(top["v"])) if top else "-"}</b><small>最大（{esc(top["org"]) if top else "-"}）</small></div></div></section>\n')
    page += tools
    for mon in mons:
        its = sorted(weeks[mon], key=lambda x: (x["d"], x["id"]), reverse=True)
        page += (f'<section class="lk-week" id="w{mon}"><h2><span>{esc(leak_span(mon, its))}（{len(its)}件）</span>'
                 f'<a href="{mon}.html">大きい順で見る ›</a></h2><ul class="lk-list">'
                 + "".join(leak_card(x, "../") for x in its) + "</ul></section>\n")
    page += ('<p class="lk-note">件数は各社の公表値です。「続報」は前に載せた件の更新です。毎週土曜11時に、その週の漏えいを号外として公式SNSで配信しています。</p>\n'
             f'<script src="{asset("../", "leaks.js")}"></script>\n' + foot("../"))
    (ldir / "index.html").write_text(page, encoding="utf-8")
    (ldir / "leaks.json").write_text(json.dumps({"updated": upd, "total": len(leaks), "weeks": wdata}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"leaks: {len(leaks)} lines, {len(mons)} weeks")
    return [(f"{BASE}leaks/", upd)] + urls


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "posts").mkdir(parents=True)
    shutil.copytree(ROOT / "static", OUT / "static")
    shutil.copy(ROOT / "glossary.json", OUT / "glossary.json")
    if SHOW_COUNTER:
        (OUT / "static" / "counter.js").write_text(COUNTER_JS % GC, encoding="utf-8")
    (OUT / "static" / "stamp.js").write_text(STAMP_JS, encoding="utf-8")
    (OUT / "static" / "kun.js").write_text(KUN_JS, encoding="utf-8")   # v21
    (OUT / "static" / "topic.js").write_text(TOPIC_JS, encoding="utf-8")   # v24: also used by issue / motto / leak week pages
    with open(OUT / "static" / "style.css", "a", encoding="utf-8") as f:   # v18
        f.write(GL_CSS + VS_CSS + KUN_CSS + LEAK_CSS + MOTTO_CSS)
    make_icons()
    (OUT / "manifest.webmanifest").write_text(manifest(), encoding="utf-8")
    for f in (OUT / "static").iterdir():
        if f.is_file() and f.suffix in (".css", ".js"):
            VER[f.name] = hashlib.sha1(f.read_bytes()).hexdigest()[:8]
    posts = load_posts()
    TERM_URL.update(term_slugs())
    COMPARISONS[:] = load_comparisons()   # v19
    # v19: keep the per-page glossary JSON small (easy / comparisons are only used on glossary pages)
    gl_out = {k: v for k, v in glossary.items() if k != "comparisons"}
    gl_out["terms"] = [dict({k: v for k, v in t.items() if k != "easy"}, u=f"{BASE}glossary/{quote(TERM_URL[t['term']])}.html") for t in glossary["terms"]]
    gl_json = gl_out   # v24: cut down per page by gl_for()
    latest = posts[0] if posts else None
    LEAKS[:] = leaks_of(posts)   # v22
    MOTTO[:] = load_motto()   # v23
    issue_dates = sorted(p["date"] for p in posts)
    make_cards(posts)   # v24

    # issues
    for p in posts:
        url = f"{BASE}posts/{p['slug']}.html"
        (OUT / "posts" / f"{p['slug']}.html").write_text(render_issue(p, "../", url, gl_json, latest=latest, issue_dates=issue_dates), encoding="utf-8")

    # top = latest issue in full
    site_ld = jsonld({"@context": "https://schema.org", "@type": "WebSite", "name": cfg["site_title"],
                      "alternateName": ["it-chokan", "IT朝刊（it-chokan）", "アイティーちょうかん"], "url": BASE,
                      "inLanguage": "ja", "description": cfg["site_description"],
                      "publisher": PUBLISHER})
    if latest:
        page = render_issue(latest, "", BASE, gl_json, is_top=True, extra_head=site_ld, latest=latest, issue_dates=issue_dates)
    else:
        page = head(cfg["site_title"], cfg["site_description"], BASE, "", "website", extra=site_ld)
        page += f'<p class="lead">{esc(cfg["site_description"])}</p><p>最初の朝刊を準備中です。</p>\n' + foot("")
    (OUT / "index.html").write_text(page, encoding="utf-8")

    # archive
    rows = archive_rows(posts)
    page = head(f"バックナンバー｜{cfg['site_title']}", f"{cfg['site_title']}の直近{KEEP_DAYS}日分の朝刊一覧。", f"{BASE}archive/", "../", "website")
    page += f'<h1 class="title"><span class="line sec">バックナンバー</span></h1>\n<p class="lead">直近{KEEP_DAYS}日分の朝刊です。それより前の号は、<a href="../search/">検索</a>や<a href="../glossary/">用語集</a>から読めます。</p>\n<ul class="archive">\n'
    month = None
    for d, p in rows:
        if (d.year, d.month) != month:
            month = (d.year, d.month)
            page += f'<li class="month">{d.year}年{d.month}月</li>\n'
        if p:
            badge = '<span class="rc">遅れて掲載</span>' if p.get("recovered") else ""
            page += (f'<li><a href="../posts/{p["slug"]}.html"><span class="ad">{jdate(d)}</span>{badge}'
                     f'<span class="at">{title_html(p["title"], p["slug"])}</span></a></li>\n')
        else:
            page += f'<li class="off"><span class="ad">{jdate(d)}</span><span class="at">休刊</span></li>\n'
    page += "</ul>\n" + foot("../")
    (OUT / "archive").mkdir()
    (OUT / "archive" / "index.html").write_text(page, encoding="utf-8")

    # /latest/ : kept for links already shared (Threads profile). v10: goes to the top page (= latest issue)
    (OUT / "latest").mkdir()
    target = "../"
    (OUT / "latest" / "index.html").write_text(
        f'<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
        f'<meta http-equiv="refresh" content="0; url={target}"><link rel="canonical" href="{BASE}">'
        f'<title>{esc(cfg["site_title"])}</title></head><body><a href="{target}">最新の朝刊へ</a></body></html>',
        encoding="utf-8")

    # 404 : turn dead links (incl. issues past 90 days) into a way to today's issue
    page = head(f"ページが見つかりません｜{cfg['site_title']}", cfg["site_description"], "", BASE, "website", robots="noindex")
    page += '<section class="nf"><h1 class="title"><span class="line sec">ページが見つかりません</span></h1>'
    page += f'<p>お探しのページは、URLが変わったか削除された可能性があります。</p>'
    if latest:
        page += (f'<a class="nf-card" href="{BASE}"><span class="ad">{jdate(latest["date"])}の朝刊</span>'
                 f'<span class="at">{title_html(latest["title"])}</span><span class="go">今日の朝刊を読む →</span></a>')
    page += f'<p><a href="{BASE}archive/">バックナンバーを見る</a></p></section>\n' + foot(BASE)
    (OUT / "404.html").write_text(page, encoding="utf-8")

    # search (v9)
    s_cut = (TODAY - timedelta(days=SEARCH_DAYS - 1)).isoformat()
    entries = [e for p in posts if p["date"] >= s_cut for e in search_entries(p)]
    (OUT / "search.json").write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "search").mkdir()
    page = head(f"記事を検索｜{cfg['site_title']}", f"{cfg['site_title']}の過去1年分の記事を全文検索。", f"{BASE}search/", "../", "website")
    page += SEARCH_BODY + f'<script src="{asset("../", "search.js")}"></script>\n' + foot("../")
    (OUT / "search" / "index.html").write_text(page, encoding="utf-8")

    # about
    page = head(f"このサイトについて｜{cfg['site_title']}", "IT朝刊の記事の選び方、事実確認と出典の方針。", f"{BASE}about.html", "", "website")
    page += ABOUT_BODY + foot("")
    (OUT / "about.html").write_text(page, encoding="utf-8")

    # RSS
    items = "".join(
        f"<item><title>{esc(title_plain(p['title']))}</title><link>{BASE}posts/{p['slug']}.html</link><guid>{BASE}posts/{p['slug']}.html</guid><pubDate>{format_datetime(datetime.fromisoformat(p['date'] + PUB_TIME))}</pubDate><description>{esc(p['summary'])}</description></item>"
        for p in posts[:30])
    (OUT / "feed.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{esc(cfg["site_title"])}</title><link>{BASE}</link><description>{esc(cfg["site_description"])}</description>{items}</channel></rss>',
        encoding="utf-8")

    # article pages (v14)
    tp_urls = build_topics(posts, latest, gl_json)

    # glossary (v13)
    gl_urls = build_glossary(posts)
    vs_urls = build_comparisons()   # v19
    wk_urls = build_weekly(posts)   # v19
    wk_urls += build_kun()   # v21
    wk_urls += build_leaks(posts, LEAKS)   # v22
    wk_urls += build_motto()   # v23

    # sitemap + robots
    ld = latest["date"] if latest else ""
    urls = [(BASE, ld), (f"{BASE}archive/", ld), (f"{BASE}search/", ld), (f"{BASE}about.html", ""), (f"{BASE}glossary/", ld)] + [(f"{BASE}posts/{p['slug']}.html", p["date"]) for p in posts] + tp_urls + gl_urls + vs_urls + wk_urls
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for u, d in urls:
        sm += f"<url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>\n"
    sm += "</urlset>\n"
    (OUT / "sitemap.xml").write_text(sm, encoding="utf-8")
    (OUT / "robots.txt").write_text(ROBOTS.format(base=BASE), encoding="utf-8")
    (OUT / "llms.txt").write_text(llms_txt(posts), encoding="utf-8")   # v18
    (OUT / ".nojekyll").write_text("")
    # IndexNow (v15): key file + list of recently changed URLs (the workflow posts it after deploy)
    if INDEXNOW_KEY:
        (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
        recent = (TODAY - timedelta(days=1)).isoformat()
        fresh = [u for u, d in urls if d and d[:10] >= recent]
        ROOT.joinpath("_indexnow").mkdir(exist_ok=True)
        ROOT.joinpath("_indexnow", "urls.json").write_text(json.dumps(
            {"host": BASE.split("/")[2], "key": INDEXNOW_KEY, "keyLocation": f"{BASE}{INDEXNOW_KEY}.txt",
             "urlList": fresh[:10000]}, ensure_ascii=False), encoding="utf-8")
        print(f"indexnow: {len(fresh)} urls")
    closed = sum(1 for _, p in rows if p is None)
    print(f"search: {len(entries)} entries, {(OUT / 'search.json').stat().st_size} bytes")
    print(f"built {len(posts)} posts, {closed} closed days -> {OUT} (base {BASE}) latest={ld or '-'} "
          f"gsv={'on' if GSV else 'off'} goatcounter={'on' if GC else 'off'} counter={'on' if SHOW_COUNTER else 'off'}")

if __name__ == "__main__":
    build()
