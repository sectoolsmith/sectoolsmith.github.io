#!/usr/bin/env python3
"""Check the sources and the built site. Run after tools/build.py.

    python3 tools/check.py            # exit code 1 when a check fails
    python3 tools/check.py --links    # also request every external link (needs network access)

What is checked:
  src/rules/*.md, src/pages/*.md   length of titles and descriptions, size of rule pages, wording
  docs/**/*.html                   well-formed HTML, one h1, head tags, no inline style or script,
                                   every internal link and fragment resolves, unique ids, titles
                                   and descriptions, JSON-LD parses, images have alt text
  docs/                            sitemap and robots.txt agree with the pages
  every file                       nothing private: local paths and e-mail addresses, and the terms of a
                                   file named in SITE_PRIVATE_TERMS (kept outside the repository)
  src/static/site.css              colour contrast of every text and background pair (WCAG AA)

Standard library only. Python 3.9 or newer.
"""
from __future__ import annotations

import argparse
import html.parser
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "docs")
WORK = os.path.join(ROOT, "build")

sys.path.insert(0, HERE)
import md  # noqa: E402

with open(os.path.join(SRC, "site.json"), encoding="utf-8") as _fh:
    CFG = json.load(_fh)
BASE = CFG["base_url"].rstrip("/")
OWN = (BASE + "/", CFG["site_repo"])        # addresses that exist only once the site is published

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

# Nothing that belongs to an employer, a private project or a private machine may reach the site.
# The patterns kept here are generic: a path that gives away a local user name, and an e-mail address.
# A maintainer keeps terms of their own in a file outside this repository, one regular expression per
# line (lines that start with # are comments), and names the file in the variable SITE_PRIVATE_TERMS.
GENERIC_PRIVATE = [
    r"/Users/[A-Za-z0-9._-]+", r"/home/[a-z][a-z0-9._-]*", r"[A-Za-z]:\\Users\\",
    r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com)[A-Za-z0-9.-]+\.(?:com|org|net|io|dev|id|sg|in|uk)\b",
]
PRIVATE_OK = re.compile(r"git@github\.com|@scope/name|\.example(?:\.com|\.org|\.net)?\b|@example\.|/home/runner\b", re.I)


def load_private():
    """The pattern for private strings, and how many of its terms came from the maintainer's own file."""
    terms, extra = list(GENERIC_PRIVATE), 0
    listed = os.environ.get("SITE_PRIVATE_TERMS")
    if listed:
        with open(listed, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    re.compile(line)
                    terms.append(line)
                    extra += 1
    return re.compile("|".join("(?:%s)" % term for term in terms), re.I), extra


PRIVATE, PRIVATE_EXTRA = load_private()


def private_lines(raw: str) -> list:
    """Line numbers of private strings in a text. The strings themselves are not repeated in the output."""
    lines = set()
    for found in PRIVATE.finditer(raw):
        if not PRIVATE_OK.search(raw[max(0, found.start() - 12):found.end() + 12]):
            lines.add(raw.count("\n", 0, found.start()) + 1)
    return sorted(lines)


DASHES = re.compile("[–—]")
MARKETING = re.compile(
    r"\b(powerful|seamless(ly)?|robust|cutting[- ]edge|state[- ]of[- ]the[- ]art|blazing(ly)?|world[- ]class"
    r"|best[- ]in[- ]class|revolutionary|game[- ]chang\w+|effortless(ly)?|leverag\w+|supercharg\w+|delve\w*"
    r"|unlock\w*|comprehensive)\b", re.I)
FIRST_PERSON = re.compile(r"\b(we|our|ours|us)\b")
AMERICAN = re.compile(
    r"\b(colors?|behaviors?|defense|favor(s|ed|ite)?|honor(s|ed)?|center(s|ed)?|catalog|gray|labeled|canceled"
    r"|modeling|fulfill|traveled|license|(organi|recogni|analy|standardi|authori|summari|prioriti|customi|optimi"
    r"|minimi|maximi|speciali|initiali|seriali|normali|centrali|finali|generali|categori|utili|emphasi|reali"
    r"|visuali|randomi|synchroni|saniti|memori)z(e|es|ed|ing|ation|ations))\b")
AI_WORDS = re.compile(r"\b(Claude|AI|LLM|language model|(AI|coding) agents?)\b")

RULE_WORDS = (200, 440)
RULE_TITLE = 60
DESCRIPTION = (110, 160)
CODE_BLOCKS = 2
CODE_LINES = 14


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, where, message):
        self.errors.append("%s: %s" % (where, message))

    def warn(self, where, message):
        self.warnings.append("%s: %s" % (where, message))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def prose_of(markdown: str) -> str:
    """The running text of a Markdown body: no code, no addresses, no directives."""
    text = re.sub(r"(?ms)^```.*?^```[ \t]*$", " ", markdown)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"\]\([^)\s]*\)", "]", text)
    text = re.sub(r"https://\S+", " ", text)
    text = re.sub(r"\{\{[^}]*\}\}", " ", text)
    return text


# -- sources ------------------------------------------------------------------------------------------

def check_sources(rep: Report) -> None:
    rules_dir = os.path.join(SRC, "rules")
    for name in sorted(os.listdir(rules_dir)):
        if not name.endswith(".md"):
            continue
        where = "src/rules/" + name
        meta, body = md.split_front_matter(read(os.path.join(rules_dir, name)))
        title, description = meta.get("title", ""), meta.get("description", "")
        if len(title) > RULE_TITLE:
            rep.error(where, "title has %d characters (limit %d)" % (len(title), RULE_TITLE))
        if description.startswith(name[:-3]) or title.startswith(name[:-3]):
            rep.error(where, "title or description starts with the rule's name: lead with what a reader looks for")
        if not DESCRIPTION[0] <= len(description) <= DESCRIPTION[1]:
            rep.error(where, "description has %d characters (wanted %d to %d)" % ((len(description),) + DESCRIPTION))
        prose = prose_of(body)
        words = len(re.findall(r"[A-Za-z0-9'][A-Za-z0-9'./-]*", re.sub(r"(?m)^#+ .*$", " ", prose)))
        if not RULE_WORDS[0] <= words <= RULE_WORDS[1]:
            rep.error(where, "%d words of prose (wanted %d to %d)" % ((words,) + RULE_WORDS))
        blocks = re.findall(r"(?ms)^```[^\n]*\n(.*?)^```[ \t]*$", body)
        if len(blocks) > CODE_BLOCKS:
            rep.error(where, "%d code blocks (limit %d)" % (len(blocks), CODE_BLOCKS))
        for block in blocks:
            lines = block.rstrip("\n").count("\n") + 1
            if lines > CODE_LINES:
                rep.error(where, "a code block of %d lines (limit %d)" % (lines, CODE_LINES))
        wording(rep, where, title + "\n" + description + "\n" + prose, ai=True)
        if re.search(r"http://", prose):
            rep.error(where, "an http:// address in the text")

    pages_dir = os.path.join(SRC, "pages")
    for folder, _, files in sorted(os.walk(pages_dir)):
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            where = os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, "/")
            meta, body = md.split_front_matter(read(os.path.join(folder, name)))
            description = meta.get("description", "")
            if meta and meta.get("kind") != "error" and not DESCRIPTION[0] <= len(description) <= DESCRIPTION[1]:
                rep.error(where, "description has %d characters (wanted %d to %d)" % ((len(description),) + DESCRIPTION))
            wording(rep, where, "\n".join([meta.get("title", ""), description, prose_of(body)]), ai=False)


def wording(rep: Report, where: str, text: str, ai: bool) -> None:
    for number, line in enumerate(text.split("\n"), 1):
        quoted = re.sub(r'"[^"\n]*"', " ", line)        # what people are quoted as asking may say "we"
        if DASHES.search(line):
            rep.error(where, "an en or em dash: %s" % line.strip()[:80])
        for pattern, label, target in ((MARKETING, "marketing word", line), (FIRST_PERSON, "first person", quoted),
                                       (AMERICAN, "American spelling", line)):
            found = pattern.search(target)
            if found:
                rep.error(where, "%s %r: %s" % (label, found.group(0), line.strip()[:80]))
        if ai:
            found = AI_WORDS.search(line)
            if found:
                rep.error(where, "a rule page mentions %r: %s" % (found.group(0), line.strip()[:80]))


# -- built pages --------------------------------------------------------------------------------------

class PageParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.problems = []
        self.ids = []
        self.links = []           # (href, text position)
        self.h1 = 0
        self.title = None
        self.meta = {}
        self.canonical = None
        self.json_ld = []
        self.images = []
        self.text = []
        self._capture = None
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "style" in a:
            self.problems.append("inline style on <%s>" % tag)
        for key in a:
            if key.startswith("on"):
                self.problems.append("event handler %s on <%s>" % (key, tag))
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
        if tag == "img":
            self.images.append(a)
        if tag == "meta":
            key = a.get("name") or a.get("property") or a.get("http-equiv")
            if key:
                self.meta[key] = a.get("content", "")
        if tag == "link":
            if a.get("rel") == "canonical":
                self.canonical = a.get("href")
            self.links.append(a.get("href", ""))
        if tag == "style":
            self.problems.append("<style> element")
        if tag == "script":
            if a.get("type") != "application/ld+json" or "src" in a:
                self.problems.append("<script> that is not a JSON-LD block")
            self._capture, self._buffer = "script", []
        if tag == "title":
            self._capture, self._buffer = "title", []
        if tag in ("iframe", "object", "embed", "form", "base"):
            self.problems.append("<%s> element" % tag)
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.problems.append("</%s> closes <%s>" % (tag, self.stack[-1] if self.stack else "nothing"))
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                self.stack.pop()
            return
        self.stack.pop()
        if self._capture == tag:
            content = "".join(self._buffer)
            if tag == "title":
                self.title = content
            else:
                self.json_ld.append(content)
            self._capture = None

    def handle_data(self, data):
        if self._capture:
            self._buffer.append(data)
        if self._capture != "script":
            self.text.append(data)


def check_site(rep: Report) -> dict:
    build = json.loads(read(os.path.join(WORK, "build.json")))
    known = {page["url"]: page for page in build["pages"]}
    files = {}
    for folder, _, names in os.walk(OUT):
        for name in names:
            rel = os.path.relpath(os.path.join(folder, name), OUT).replace(os.sep, "/")
            files[rel] = os.path.join(folder, name)

    parsed = {}
    titles, descriptions = {}, {}
    for url, page in known.items():
        rel = url.lstrip("/") + ("index.html" if url.endswith("/") else "")
        where = "docs/" + rel
        if rel not in files:
            rep.error(where, "page was not written")
            continue
        raw = read(files[rel])
        parser = PageParser()
        parser.feed(raw)
        parser.close()
        parsed[url] = parser
        for problem in parser.problems:
            rep.error(where, problem)
        if parser.stack:
            rep.error(where, "unclosed elements: %s" % parser.stack)
        if not raw.startswith("<!doctype html>\n<html lang="):
            rep.error(where, "does not start with a doctype and <html lang>")
        if parser.h1 != 1:
            rep.error(where, "%d h1 elements" % parser.h1)
        duplicate = sorted({i for i in parser.ids if parser.ids.count(i) > 1})
        if duplicate:
            rep.error(where, "ids used twice: %s" % duplicate)
        if not parser.title:
            rep.error(where, "no <title>")
        elif len(parser.title) > 70:
            rep.warn(where, "title has %d characters: %s" % (len(parser.title), parser.title))
        description = parser.meta.get("description", "")
        if not description:
            rep.error(where, "no meta description")
        elif page["kind"] != "error" and not DESCRIPTION[0] <= len(description) <= DESCRIPTION[1]:
            rep.error(where, "description has %d characters (wanted %d to %d)" % ((len(description),) + DESCRIPTION))
        if "Content-Security-Policy" not in parser.meta:
            rep.error(where, "no Content-Security-Policy")
        if "viewport" not in parser.meta:
            rep.error(where, "no viewport")
        if page["kind"] == "error":
            if parser.meta.get("robots") != "noindex":
                rep.error(where, "the error page is not marked noindex")
        else:
            if "robots" in parser.meta:
                rep.error(where, "a robots meta tag on a page that should be indexed")
            wanted = BASE + url
            if parser.canonical != wanted:
                rep.error(where, "canonical is %r, wanted %r" % (parser.canonical, wanted))
            for key in ("og:title", "og:description", "og:type", "og:url", "og:image", "og:image:alt", "twitter:card"):
                if not parser.meta.get(key):
                    rep.error(where, "no %s" % key)
            if parser.meta.get("og:url") != wanted:
                rep.error(where, "og:url differs from the canonical address")
            titles.setdefault(parser.title, []).append(url)
            descriptions.setdefault(description, []).append(url)
            if not parser.json_ld:
                rep.error(where, "no JSON-LD")
        for block in parser.json_ld:
            try:
                data = json.loads(block)
            except ValueError as err:
                rep.error(where, "JSON-LD does not parse: %s" % err)
                continue
            if data.get("@context") != "https://schema.org" or "@type" not in data:
                rep.error(where, "JSON-LD without @context or @type")
            if data.get("@type") == "TechArticle" and not re.fullmatch(r"\d{4}-\d\d-\d\d", data.get("dateModified") or ""):
                rep.error(where, "TechArticle without dateModified")
        for image in parser.images:
            if "alt" not in image:
                rep.error(where, "image without alt: %s" % image.get("src"))
            if not image.get("width") or not image.get("height"):
                rep.error(where, "image without width and height: %s" % image.get("src"))
            if not (image.get("src") or "").startswith("/"):
                rep.error(where, "image from another site: %s" % image.get("src"))
        text = " ".join(parser.text)
        if DASHES.search(text):
            rep.warn(where, "en or em dash in the text: %s" % sorted(set(DASHES.findall(text))))
        if re.search(r"\{\{[a-z][a-z-]*( [^{}]*)?\}\}", text):
            rep.error(where, "an unfilled {{placeholder}}")
        if re.search(r"\bhttp://", raw.replace("http://www.sitemaps.org", "").replace("http://www.w3.org", "")):
            rep.error(where, "an http:// address")

    for label, table in (("title", titles), ("description", descriptions)):
        for value, urls in table.items():
            if len(urls) > 1:
                rep.error("site", "the same %s on %s" % (label, urls))

    # Links and fragments.
    external = set()
    for url, parser in parsed.items():
        where = "docs" + url
        for href in parser.links:
            if not href:
                rep.error(where, "an empty href")
            elif href.startswith("https://"):
                external.add(href)
            elif href.startswith("#"):
                if href[1:] not in parser.ids:
                    rep.error(where, "fragment %s does not exist on the page" % href)
            elif href.startswith("/"):
                target, _, fragment = href.partition("#")
                if target in parsed:
                    if fragment and fragment not in parsed[target].ids:
                        rep.error(where, "fragment #%s does not exist on %s" % (fragment, target))
                elif target.lstrip("/") not in files:
                    rep.error(where, "link to %s, which does not exist" % target)
            else:
                rep.error(where, "link %r is neither /path, #fragment nor https://" % href)

    # Every page should be reachable from the home page.
    seen, queue = {"/"}, ["/"]
    while queue:
        for href in parsed[queue.pop()].links:
            target = href.partition("#")[0]
            if target in parsed and target not in seen:
                seen.add(target)
                queue.append(target)
    for url, page in known.items():
        if page["kind"] != "error" and url not in seen:
            rep.error("docs" + url, "not reachable by links from the home page")

    # Sitemap, robots.txt, llms.txt and stray files.
    sitemap = read(os.path.join(OUT, "sitemap.xml"))
    listed = re.findall(r"<loc>%s(/[^<]*)</loc><lastmod>(\d{4}-\d\d-\d\d)</lastmod>" % re.escape(BASE), sitemap)
    wanted = sorted(u for u, p in known.items() if p["kind"] != "error")
    if sorted(u for u, _ in listed) != wanted:
        rep.error("docs/sitemap.xml", "does not list exactly the pages that should be indexed")
    for url, date in listed:
        if known.get(url, {}).get("lastmod") != date:
            rep.error("docs/sitemap.xml", "lastmod of %s differs from the page" % url)
    robots = read(os.path.join(OUT, "robots.txt"))
    if "Sitemap: %s/sitemap.xml" % BASE not in robots or "Disallow" in robots:
        rep.error("docs/robots.txt", "must name the sitemap and disallow nothing")
    llms = read(os.path.join(OUT, "llms.txt"))
    for link in re.findall(r"\]\((https://[^)\s]+)\)", llms):
        if not link.startswith(BASE + "/"):
            external.add(link)
        elif link[len(BASE):] not in known:
            rep.error("docs/llms.txt", "links to %s, which is not a page" % link)
    for line in llms.split("\n"):
        if line.startswith("- ") and not re.match(r"- \[[^\]]+\]\(https://[^)\s]+\): \S", line):
            rep.error("docs/llms.txt", "a list line that is not '- [name](url): notes': %s" % line[:70])
    if not os.path.exists(os.path.join(OUT, ".nojekyll")):
        rep.error("docs", "no .nojekyll file")
    for rel, path in sorted(files.items()):
        if not rel.endswith((".html", ".txt", ".xml", ".css", ".svg", ".png", ".ico", ".nojekyll")):
            rep.warn("docs/" + rel, "a file of a kind that is not checked")
    return {"pages": len(parsed), "files": len(files), "external": sorted(external),
            "bytes": sum(os.path.getsize(p) for p in files.values())}


# -- the repository -----------------------------------------------------------------------------------

def check_tree(rep: Report) -> int:
    """Every text file that would be published with the repository, not only the built pages."""
    count = 0
    for folder, folders, names in os.walk(ROOT):
        folders[:] = sorted(d for d in folders if d not in (".git", "build", "__pycache__"))
        for name in sorted(names):
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            try:
                raw = read(path)
            except UnicodeDecodeError:
                continue                    # pictures
            count += 1
            lines = private_lines(raw)
            if lines:
                rep.error(rel, "a private or personal string on line %s" % ", ".join(str(n) for n in lines[:8]))
    return count


# -- colours ------------------------------------------------------------------------------------------

def luminance(colour: str) -> float:
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(one: str, two: str) -> float:
    a, b = sorted((luminance(one), luminance(two)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def check_colours(rep: Report) -> list:
    css = read(os.path.join(SRC, "static", "site.css"))
    blocks = re.findall(r":root\s*\{([^}]*)\}", css)
    if len(blocks) != 2:
        rep.error("site.css", "expected two :root blocks (light and dark), found %d" % len(blocks))
        return []
    rows = []
    for theme, block in zip(("light", "dark"), blocks):
        colours = dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})\s*;", block))
        pairs = [(fg, bg) for fg in ("text", "muted", "link", "accent") for bg in ("bg", "bg-soft", "bg-code")]
        pairs += [("%s-fg" % kind, "%s-bg" % kind) for kind in ("weak", "review", "inventory", "good")]
        for fg, bg in pairs:
            if fg not in colours or bg not in colours:
                rep.error("site.css", "%s theme has no --%s or --%s" % (theme, fg, bg))
                continue
            ratio = contrast(colours[fg], colours[bg])
            rows.append((theme, fg, bg, ratio))
            if ratio < 4.5:
                rep.error("site.css", "%s theme: %s on %s has contrast %.2f (4.5 needed)" % (theme, fg, bg, ratio))
    for name in re.findall(r"font-family:\s*([^;]+);", css) + re.findall(r"--(?:sans|mono):\s*([^;]+);", css):
        for font in re.split(r",\s*", name):
            if font.strip('" ') not in ("system-ui", "-apple-system", "Roboto", "Noto Sans", "sans-serif", "ui-monospace",
                                        "JetBrains Mono", "IBM Plex Mono", "Source Code Pro", "monospace", "var(--sans)",
                                        "var(--mono)", "inherit"):
                rep.error("site.css", "font %s is not on the list of free fonts" % font)
    if "@font-face" in css or "@import" in css or "url(" in css:
        rep.error("site.css", "@font-face, @import or url() in the stylesheet")
    return rows


# -- external links -----------------------------------------------------------------------------------

def check_links(rep: Report, links: list, live: bool) -> None:
    own = [link for link in links if link.startswith(OWN)]
    if not live:
        links = [link for link in links if not link.startswith(OWN)]
        print("  %d links to this site's own addresses were not requested (give --live once it is published)" % len(own))
    for number, link in enumerate(links, 1):
        request = urllib.request.Request(link.partition("#")[0], headers={"User-Agent": "link-check"}, method="GET")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                code = response.status
        except urllib.error.HTTPError as err:
            code = err.code
        except Exception as err:  # noqa: BLE001
            code = "%s" % type(err).__name__
        if code != 200:
            rep.warn("link", "%s answered %s" % (link, code))
        print("  %3d/%d  %s  %s" % (number, len(links), code, link), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--links", action="store_true", help="request every external link (needs network access)")
    ap.add_argument("--live", action="store_true",
                    help="with --links: also request the site's own addresses, which exist once it is published")
    args = ap.parse_args()
    rep = Report()
    check_sources(rep)
    facts = check_site(rep)
    scanned = check_tree(rep)
    colours = check_colours(rep)
    if args.links:
        check_links(rep, facts["external"], args.live)
    for line in rep.warnings:
        print("warning  " + line)
    for line in rep.errors:
        print("ERROR    " + line)
    worst = min(colours, key=lambda row: row[3]) if colours else None
    print("%d pages, %d files, %.1f MB, %d external links; lowest contrast %s" % (
        facts["pages"], facts["files"], facts["bytes"] / 1e6, len(facts["external"]),
        "%.2f (%s: %s on %s)" % (worst[3], worst[0], worst[1], worst[2]) if worst else "not measured"))
    print("private strings: %d files read with %d generic patterns and %s" % (
        scanned, len(GENERIC_PRIVATE),
        "%d terms from SITE_PRIVATE_TERMS" % PRIVATE_EXTRA if PRIVATE_EXTRA else "no SITE_PRIVATE_TERMS file"))
    print("%d error(s), %d warning(s)" % (len(rep.errors), len(rep.warnings)))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
