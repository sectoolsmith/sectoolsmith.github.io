#!/usr/bin/env python3
"""Build the site: everything under src/ becomes static files under docs/.

    python3 tools/build.py                    # build with today's date
    python3 tools/build.py --date 2026-12-11  # the date given to pages whose content changed

What goes in:
  src/site.json                  addresses, navigation, chapter titles
  src/pages/**.md                the pages written by hand (a name that starts with _ is a part of
                                 a generated page)
  src/rules/RULE.md              the hand-written part of each rule page
  src/upstream/weak-crypto-scan  the rule pack, triage guide, changelog and example report of one release
                                 (tools/sync_upstream.py fills this folder)
  src/static/, src/root/         stylesheet and pictures; files copied to the top of the site
  src/lastmod.json               the date each page last changed (kept by this script)

What comes out:
  docs/                          the site, as GitHub Pages serves it
  build/build.json               every page with its links, for tools/check.py (not published)

Standard library only. Python 3.9 or newer.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "docs")
WORK = os.path.join(ROOT, "build")          # not published: what the checker reads
UPSTREAM = os.path.join(SRC, "upstream", "weak-crypto-scan")
LASTMOD = os.path.join(SRC, "lastmod.json")    # the date each page last changed, kept by the build

sys.path.insert(0, HERE)
import md  # noqa: E402

esc, attr = md.esc, md.attr

CSP = "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"

# Section headings a rule page may use, in this order, and which kinds must have them.
RULE_SECTIONS = [
    "When a hit is a finding",
    "When it is harmless",
    "What a hit tells you",
    "What to check",
    "When there are many hits",
    "What to do instead",
    "What the rule cannot see",
    "References",
]
RULE_REQUIRED = {
    "weak": ["When a hit is a finding", "When it is harmless", "What to do instead"],
    "review": ["When a hit is a finding", "When it is harmless", "What to do instead"],
    "inventory": ["What to check"],
    "good": ["What a hit tells you"],
    "marker": ["What a hit tells you", "What to check"],
}
LANGUAGES = ["JavaScript", "TypeScript", "Python", "PHP", "Java", "Kotlin", "C#", "Go", "Ruby", "Perl", "Swift",
             "Objective-C", "C", "Shell", "SQL", "YAML", "XML", "Config files", "Any"]

# The triage guide is written as one file with cross-references by section number. On the site it is
# split into pages, so each such reference is replaced by a link. Every entry must match exactly once.
TRIAGE_REWRITES = [
    ("See the next section.",
     "See [Password hashing and key derivation](/weak-crypto-scan/guide/password-hashing/)."),
    ("To read such a file, use the scanner's `--mask` (SKILL.md, step 4).",
     "To read such a file, use the scanner's [`--mask`](/weak-crypto-scan/usage/#secrets-in-the-output)."),
    ("See step 5 of the workflow.",
     "See [what a regex cannot see](/weak-crypto-scan/claude-skill/#5-check-what-a-regex-cannot-see)."),
    ("For passwords the comparison is the smaller problem: see Password hashing.",
     "For passwords the comparison is the smaller problem: see "
     "[Password hashing](/weak-crypto-scan/guide/password-hashing/)."),
    ("See section 6.", "See [Keeping perspective](/weak-crypto-scan/guide/#keeping-perspective)."),
    ("several of the weaknesses above", "several of the weaknesses from the other chapters"),
    ("against the matching section above", "against the matching chapter of this guide"),
    ("follow the hashing and randomness sections",
     "follow the [hashing](/weak-crypto-scan/guide/hashing/) and "
     "[randomness](/weak-crypto-scan/guide/randomness/) chapters"),
    ("`openssl_encrypt` follows the cipher section",
     "`openssl_encrypt` follows the [cipher](/weak-crypto-scan/guide/ciphers/) chapter"),
    ("treat those under randomness", "treat those under [randomness](/weak-crypto-scan/guide/randomness/)"),
    ("in sections 4 and 5",
     "in the rule chapters and in [What to use instead](/weak-crypto-scan/guide/what-to-use-instead/)"),
]
TITLE_LIMIT = 70    # a longer <title> loses the site's name, so that search results show the page's own words
CONTENTS_RE = re.compile(r"^\s+- \[(?P<title>[^\]]+)\]\(#[^)]+\): (?P<rules>.+)$")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


class BuildError(Exception):
    pass


def shown(path: str) -> str:
    """The path as messages give it: for a file of the repository, from the repository's root."""
    return os.path.relpath(path, ROOT) if path.startswith(ROOT + os.sep) else path


def where_of(err: Exception, otherwise: str) -> str:
    """The file an error is about. Some errors carry a bare name or none: then otherwise."""
    name = getattr(err, "filename", None)
    return shown(name) if isinstance(name, str) and os.path.isabs(name) else otherwise


def why(err: Exception) -> str:
    """What went wrong, without the path. An error of the operating system can come without its usual text."""
    if isinstance(err, OSError):
        return err.strerror or str(err.args[0] if err.args else type(err).__name__)
    return str(err)


def read(path: str) -> str:
    """Read a text file of the sources. A file that cannot be read or is not UTF-8 is named in the error."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError as err:
        raise BuildError("%s: %s" % (shown(path), err.strerror or err)) from None
    except UnicodeDecodeError as err:
        raise BuildError("%s is not UTF-8 text: %s" % (shown(path), err.reason)) from None


def read_bytes(path: str) -> bytes:
    """Read a file that the site carries as it is. A file that cannot be read is named in the error."""
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as err:
        raise BuildError("%s: %s" % (shown(path), err.strerror or err)) from None


def read_json(path: str):
    """Load a JSON file. A file that is missing or does not parse is named in the error, and so is one with half
    of a surrogate pair in a string: that is no character, and no page with it could be written."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except OSError as err:
        raise BuildError("%s: %s" % (shown(path), err.strerror or err)) from None
    except UnicodeEncodeError:
        raise BuildError("%s: a string in it holds half of a surrogate pair, which is no character"
                         % shown(path)) from None
    except ValueError as err:
        raise BuildError("%s is not valid JSON: %s" % (shown(path), err)) from None
    return data


def write(path: str, data) -> None:
    """Write text, with Unix line ends, or bytes as they are."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(data, bytes):
        with open(path, "wb") as fh:
            fh.write(data)
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(data)


def is_date(text) -> bool:
    """True for a date that exists, written YYYY-MM-DD in ASCII digits."""
    if not (isinstance(text, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text)):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def check_name(path: str) -> None:
    """Refuse a path of the repository in which a name holds a NUL or half of a surrogate pair, or is longer than
    255 bytes: a NUL cannot be in a file name, half a pair cannot be written as UTF-8, and most file systems stop
    at 255 bytes."""
    for name in os.path.relpath(path, ROOT).split(os.sep):
        try:
            size = len(name.encode("utf-8"))
        except UnicodeEncodeError:
            size = -1
        if size < 0 or "\x00" in name:
            raise BuildError("%s cannot be the name of a file or folder: it holds a NUL or half of a surrogate pair"
                             % ascii(name))
        if size > 255:
            raise BuildError("a name that starts %s is %d bytes long, and most file systems take 255 at most"
                             % (ascii(name[:40]), size))


def same_name(path: str) -> str:
    """The key two paths share when some file systems take them for one: they differ only in case, or in the
    Unicode form of a letter, such as an accented letter kept as one character or as a letter and a mark."""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", path).casefold())


def check_plan(plan: list) -> None:
    """Refuse a plan that could not be written, or not in the same way on every system: a target outside docs/,
    build/ and src/lastmod.json; a file written twice; a name needed as a file and as a folder; two files or two
    folders that some file systems take for one (see same_name); a name check_name refuses. A path is judged
    after os.path.normpath, so ".." cannot lead out of those places."""
    files, folders = {}, {}
    for path, _ in plan:
        path = os.path.normpath(path)
        if not (path == LASTMOD or path.startswith((OUT + os.sep, WORK + os.sep))):
            raise BuildError("refusing to write %s: it is outside docs/, build/ and src/lastmod.json" % shown(path))
        check_name(path)
        key = same_name(path)
        if key in files:
            if files[key] == path:
                raise BuildError("%s would be written twice: two sources give that file" % shown(path))
            raise BuildError("%s and %s are one file on some systems: they differ only in case or in the Unicode "
                             "form of a letter" % (shown(files[key]), shown(path)))
        files[key] = path
        folder = os.path.dirname(path)
        while folder != os.path.dirname(folder):
            first = folders.setdefault(same_name(folder), (folder, path))[0]
            if first != folder:
                raise BuildError("%s and %s are one folder on some systems: they differ only in case or in the "
                                 "Unicode form of a letter" % (shown(first), shown(folder)))
            folder = os.path.dirname(folder)
    for key, path in files.items():
        if key in folders:
            raise BuildError("%s would be a file and a folder at once: %s needs it as a folder"
                             % (shown(path), shown(folders[key][1])))


def long_date(iso: str) -> str:
    year, month, day = (int(part) for part in iso.split("-"))
    return "%d %s %d" % (day, MONTHS[month - 1], year)


def rule_slug(name: str) -> str:
    return name.lower().replace("_", "-")


class Page:
    def __init__(self, url, title, description, body, **kw):
        self.url = url                      # '/weak-crypto-scan/install/' or '/404.html'
        self.title = title                  # plain text, without the site's name
        self.description = description      # plain text
        self.body = body                    # HTML of the page below its heading
        self.h1 = kw.get("h1") or esc(title)            # HTML
        self.head_extra = kw.get("head_extra", "")      # HTML between the heading and the body
        self.kind = kw.get("kind", "doc")               # home | doc | rule | guide | error
        self.crumbs = kw.get("crumbs", [])              # [(label, url)], without the page itself
        self.crumb_label = kw.get("crumb_label") or title
        self.nav_url = kw.get("nav_url", url)           # the navigation entry to mark
        self.toc = kw.get("toc", [])                    # [(id, html)]
        self.pager = kw.get("pager", (None, None))      # ((label, url), (label, url))
        self.source = kw.get("source")                  # where this page's text is kept (a URL)
        self.full_title = kw.get("full_title")          # the whole <title>, when the default will not do
        self.lastmod = None
        self.links = []                                 # internal links found in the body: (url, fragment)

    @property
    def path(self) -> str:
        return self.url.lstrip("/") + ("index.html" if self.url.endswith("/") else "")

    def digest(self) -> str:
        data = "\x00".join([self.title, self.description, self.h1, self.head_extra, self.body])
        return hashlib.sha256(data.encode("utf-8")).hexdigest()[:16]


class Site:
    def __init__(self, build_date: str):
        self.date = build_date
        self.cfg = read_json(os.path.join(SRC, "site.json"))
        self.base = self.cfg["base_url"].rstrip("/")
        self.tool = self.cfg["tool"]
        self.pack = read_json(os.path.join(UPSTREAM, "rules.json"))
        self.source = read_json(os.path.join(UPSTREAM, "source.json"))
        self.rules = {}
        for rule in self.pack["rules"]:
            self.rules[rule["name"]] = dict(rule, marker=False)
        for marker in self.pack["markers"]:
            self.rules[marker["name"]] = dict(marker, marker=True, regex=None, match=[], nomatch=[])
        self.rule_url = {name: "/weak-crypto-scan/rules/%s/" % rule_slug(name) for name in self.rules}
        no_link = self.cfg.get("no_instead_link", [])
        if not (isinstance(no_link, list) and all(isinstance(name, str) for name in no_link)):
            raise BuildError("site.json: no_instead_link must be a list of rule names")
        unknown = [name for name in no_link if name not in self.rules]
        if unknown:
            raise BuildError("site.json: no_instead_link names rules that do not exist: %s" % unknown)
        self.cwe = read_json(os.path.join(SRC, "cwe.json"))
        self.vars = {
            "version": self.source["version"],
            "tag": self.source["ref"],
            "commit": self.source["commit"][:7],
            "rules": str(len(self.pack["rules"])),
            "samples": str(sum(len(r["match"]) + len(r["nomatch"]) for r in self.pack["rules"])),
            "excludes": str(len(self.pack["default_excludes"])),
            "repo": self.tool["repo"],
            "raw": "https://raw.githubusercontent.com/sectoolsmith/weak-crypto-scan/%s" % self.source["ref"],
            "blob": "%s/blob/%s" % (self.tool["repo"], self.source["ref"]),
        }
        self.pages: list = []
        self.external: dict = {}            # external URL -> set of pages that link to it
        self.guide_extra = [("What to use instead", "/weak-crypto-scan/guide/what-to-use-instead/")]
        self.chapters = []                  # filled by load_triage
        self.rule_chapter = {}              # rule name -> chapter
        self.rule_meta = {}                 # rule name -> front matter of its page
        self.css_name = None

    # -- text helpers -------------------------------------------------------------------------------

    def fill(self, text: str) -> str:
        """Replace {{version}} and the other values that come from the release."""
        def one(match):
            return self.vars.get(match.group(1), match.group(0))
        return re.sub(r"\{\{([a-z]+)\}\}", one, text)

    def options(self, page_url: str, own_rule: str = None, heading_offset: int = 0, directive=None) -> md.Options:
        found = []

        def link(url: str) -> str:
            if url.startswith("#"):
                found.append((page_url, url[1:]))
            elif url.startswith("/"):
                target, _, fragment = url.partition("#")
                found.append((target, fragment))
            elif url.startswith("https://"):
                self.external.setdefault(url, set()).add(page_url)
            else:
                raise BuildError("%s: link %r is neither https://, /site/path/ nor #fragment" % (page_url, url))
            return url

        def code(text: str):
            if text in self.rules and text != own_rule:
                found.append((self.rule_url[text], ""))
                return '<a class="rule-ref" href="%s"><code>%s</code></a>' % (self.rule_url[text], esc(text))
            return None

        opts = md.Options(link=link, code=code, directive=directive, heading_offset=heading_offset)
        opts.found = found
        return opts

    def badge(self, kind: str) -> str:
        return '<span class="badge badge-%s">%s</span>' % (kind, kind)

    def rule_link(self, name: str) -> str:
        return '<a class="rule-ref" href="%s"><code>%s</code></a>' % (self.rule_url[name], esc(name))

    def rule_table(self, names: list, page: list, label: str = "Rules") -> str:
        rows = []
        for name in names:
            rule = self.rules[name]
            page.append((self.rule_url[name], ""))
            rows.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                self.rule_link(name), self.badge(rule["kind"]), esc(rule["meaning"])))
        return ('<div class="table-wrap" role="group" aria-label="%s" tabindex="0"><table class="rule-table">\n'
                '<thead><tr><th scope="col">Rule</th>'
                '<th scope="col">Kind</th><th scope="col">What a hit means, in the scanner\'s words</th></tr></thead>\n'
                "<tbody>\n%s\n</tbody>\n</table></div>" % (attr(label), "\n".join(rows)))

    def add(self, page: Page, found: list = ()) -> Page:
        if any(p.url == page.url for p in self.pages):
            raise BuildError("two pages want the address %s" % page.url)
        page.links.extend(found)
        self.pages.append(page)
        return page

    # -- the triage guide ---------------------------------------------------------------------------

    def load_triage(self) -> None:
        text = read(os.path.join(UPSTREAM, "triage.md"))
        for old, new in TRIAGE_REWRITES:
            if text.count(old) != 1:
                raise BuildError("triage.md: expected exactly one %r, found %d" % (old, text.count(old)))
            text = text.replace(old, new)
        intro, parts = md.sections(text)
        parts = [(title, re.sub(r"\n---\s*$", "", body).strip()) for title, body in parts]
        by_title = dict(parts)
        titles = [title for title, _ in parts]
        expected = ["Contents", "1. The test every hit has to pass", "2. Severity",
                    "3. Things that are usually not findings", "4. Rule groups", "5. What to use instead",
                    "6. Keeping perspective"]
        if titles != expected:
            raise BuildError("triage.md: sections changed: %s" % titles)
        lead = intro.replace("# Triage guide", "").strip()
        if "\n" in lead or not lead.startswith("How to decide"):
            raise BuildError("triage.md: the opening paragraph changed")
        self.triage_lead = lead
        self.triage_sections = [(title.split(". ", 1)[1], by_title[title]) for title in expected[1:4] + expected[5:]]

        listed = []
        for line in by_title["Contents"].split("\n"):
            match = CONTENTS_RE.match(line)
            if match:
                listed.append((match.group("title"), re.findall(r"`([A-Z0-9_]+)`", match.group("rules"))))
        group_intro, groups = md.sections(by_title["4. Rule groups"], level=3)
        if group_intro.strip():
            raise BuildError("triage.md: text before the first rule group")
        if [t for t, _ in groups] != [t for t, _ in listed]:
            raise BuildError("triage.md: the contents list and the rule groups differ")
        configured = {c["group"]: c for c in self.cfg["chapters"]}
        if list(configured) != [t for t, _ in listed]:
            raise BuildError("site.json: chapters do not match the rule groups of triage.md: %s" % [t for t, _ in listed])
        for (title, names), (_, body) in zip(listed, groups):
            unknown = [n for n in names if n not in self.rules]
            if unknown:
                raise BuildError("triage.md: group %s lists unknown rules %s" % (title, unknown))
            slug = configured[title]["slug"]
            inline = bool(configured[title].get("inline"))      # a short group: a section of the guide's first page
            see_also = configured[title].get("see_also", [])
            if not (isinstance(see_also, list) and all(
                    isinstance(item, list) and len(item) == 3 and all(isinstance(part, str) and part.strip() for part in item)
                    for item in see_also)):
                raise BuildError("site.json: see_also of chapter %s must be a list of [label, link, note]" % slug)
            if inline and see_also:
                raise BuildError("site.json: chapter %s is a section of the guide's first page, so it cannot "
                                 "have see_also" % slug)
            url = "/weak-crypto-scan/guide/%s/" % slug
            chapter = dict(configured[title], rules=names, text=body.strip(), inline=inline,
                           url="/weak-crypto-scan/guide/#%s" % slug if inline else url,
                           target=("/weak-crypto-scan/guide/", slug) if inline else (url, ""))
            self.chapters.append(chapter)
            for name in names:
                if name in self.rule_chapter:
                    raise BuildError("triage.md: rule %s is in two groups" % name)
                self.rule_chapter[name] = chapter
        missing = [n for n in self.rules if n not in self.rule_chapter]
        if missing:
            raise BuildError("triage.md: no group lists %s" % missing)

    def guide_note(self, what: str, found: list = None) -> str:
        if found is None:
            return ('<p class="note">%s the triage guide that ships with weak-crypto-scan %s '
                    '(<a href="%s/skills/weak-crypto-scan/references/triage.md"><code>references/triage.md</code></a>). '
                    "It is written for a person or an AI agent who has a list of scanner hits and has to decide "
                    "which of them are findings.</p>" % (what, esc(self.vars["version"]), attr(self.vars["blob"])))
        found.append(("/weak-crypto-scan/guide/", ""))
        return ('<p class="note">%s the <a href="/weak-crypto-scan/guide/">triage guide</a> that ships with '
                "weak-crypto-scan %s.</p>" % (what, esc(self.vars["version"])))

    def build_guide(self) -> None:
        guide_url = "/weak-crypto-scan/guide/"
        instead_label, instead_url = self.guide_extra[0]
        instead_title = "What to use instead of MD5, SHA-1, DES, ECB and Math.random"
        triage_src = "%s/skills/weak-crypto-scan/references/triage.md" % self.vars["blob"]
        self.external.setdefault(triage_src, set()).add(guide_url)
        crumbs = [("Home", "/"), (self.tool["name"], self.tool["path"])]
        sections = dict(self.triage_sections)
        paged = [c for c in self.chapters if not c["inline"]]

        # The first page: the general sections, the list of chapters, and the groups too short for a page.
        opts = self.options(guide_url)
        found = opts.found
        parts = ['<p class="lead">%s</p>' % md.inline(self.triage_lead, opts), self.guide_note("This is")]
        for title in ("The test every hit has to pass", "Severity", "Things that are usually not findings"):
            parts.append(md.render("## %s\n\n%s" % (title, sections[title]), opts))
        items = []
        for chapter in self.chapters:
            found.append(chapter["target"])
            names = " ".join(self.rule_link(n) for n in chapter["rules"])
            found.extend((self.rule_url[n], "") for n in chapter["rules"])
            items.append('<li><a href="%s">%s</a><span class="chapter-rules">%s</span></li>' % (
                "#" + chapter["slug"] if chapter["inline"] else chapter["url"], esc(chapter["group"]), names))
        opts.headings.append((2, opts.unique_id("rule-groups"), "Rule groups"))
        parts.append('<h2 id="rule-groups">Rule groups</h2>\n<p>One chapter for each group of rules. Each says what '
                     "makes a hit of those rules a finding and what usually does not. The two shortest groups "
                     'follow on this page.</p>\n<ul class="chapter-list">\n%s\n</ul>' % "\n".join(items))
        for chapter in self.chapters:
            if chapter["inline"]:
                before = len(opts.headings)
                parts.append(md.render("## %s\n\n%s" % (chapter["group"], chapter["text"]), opts))
                if opts.headings[before][1] != chapter["slug"]:
                    raise BuildError("site.json: the slug of %s must be %s" % (chapter["group"], opts.headings[before][1]))
                parts.append(self.rule_table(chapter["rules"], found, "Rules: %s" % chapter["group"]))
        found.append((instead_url, ""))
        opts.headings.append((2, opts.unique_id("what-to-use-instead"), esc(instead_label)))
        parts.append('<h2 id="what-to-use-instead">%s</h2>\n<p>The replacement for each weak choice, in one table: '
                     '<a href="%s">%s</a>.</p>' % (esc(instead_label), instead_url, esc(instead_title)))
        parts.append(md.render("## Keeping perspective\n\n%s" % sections["Keeping perspective"], opts))
        toc = [(ident, inner) for level, ident, inner in opts.headings if level == 2]
        self.add(Page(
            guide_url, "Triage guide: how to judge a weak-crypto hit",
            "How to decide whether a scanner hit is a finding: the test every hit must pass, how to rate "
            "severity, what is usually harmless, and a chapter per rule group.",
            "\n".join(parts), h1="Triage guide: how to judge a hit", kind="guide", crumbs=crumbs,
            crumb_label="Triage guide", toc=toc, source=triage_src,
            pager=(None, (paged[0]["group"], paged[0]["url"]))), found)

        for index, chapter in enumerate(paged):
            opts = self.options(chapter["url"], heading_offset=-1)
            found = opts.found
            body = [self.guide_note("One chapter of", found), md.render(chapter["text"], opts)]
            body.append('<h2 id="rules-in-this-chapter">Rules in this chapter</h2>')
            body.append(self.rule_table(chapter["rules"], found, "Rules in this chapter"))
            # Where a reader of this chapter usually goes next: the table of replacements, and what site.json names.
            see = [(instead_title, instead_url, "replacements for the common weak choices, in one table")]
            see += [tuple(item) for item in chapter.get("see_also", [])]
            items = []
            for label, link, note in see:
                found.append((link, ""))
                items.append('<li><a href="%s">%s</a>: %s</li>' % (attr(link), esc(label), esc(note)))
            body.append('<h2 id="%s">See also</h2>\n<ul>\n%s\n</ul>' % (opts.unique_id("see-also"), "\n".join(items)))
            before = paged[index - 1] if index else None
            after = paged[index + 1] if index + 1 < len(paged) else None
            pager = ((before["group"], before["url"]) if before else ("Triage guide", guide_url),
                     (after["group"], after["url"]) if after else (instead_label, instead_url))
            self.add(Page(
                chapter["url"], chapter["title"], chapter["description"], "\n".join(body), kind="guide",
                crumbs=crumbs + [("Triage guide", guide_url)], crumb_label=chapter["group"],
                nav_url=chapter["url"], source=triage_src, pager=pager), found)

        # The table of replacements: a page of its own, because it is what people look for by itself.
        opts = self.options(instead_url)
        found = opts.found
        body = [self.guide_note("One section of", found), md.render(sections[instead_label], opts)]
        items = []
        for chapter in self.chapters:
            found.append(chapter["target"])
            items.append('<li><a href="%s">%s</a></li>' % (chapter["url"], esc(chapter["group"])))
        opts.headings.append((2, opts.unique_id("by-rule-group"), "How to judge the hits, by rule group"))
        body.append('<h2 id="by-rule-group">How to judge the hits, by rule group</h2>\n<p>Each chapter of the triage '
                    "guide says when a hit of its rules is a finding, and each rule page gives the replacement in "
                    'more detail.</p>\n<ul class="columns">\n%s\n</ul>' % "\n".join(items))
        self.add(Page(
            instead_url, instead_title,
            "Replacements for weak crypto in one table: SHA-256 for MD5 and SHA-1, Argon2id for fast "
            "password hashes, AES-GCM for DES and ECB, a CSPRNG for Math.random.",
            "\n".join(body), kind="guide", crumbs=crumbs + [("Triage guide", guide_url)], crumb_label=instead_label,
            nav_url=instead_url, source=triage_src, pager=((paged[-1]["group"], paged[-1]["url"]), None)), found)

    # -- rule pages ---------------------------------------------------------------------------------

    def load_rule_page(self, name: str):
        path = os.path.join(SRC, "rules", name + ".md")
        if not os.path.exists(path):
            raise BuildError("no page for rule %s (src/rules/%s.md)" % (name, name))
        meta, body = md.split_front_matter(read(path))
        where = "src/rules/%s.md" % name
        for key in ("title", "description", "languages", "related"):
            if not meta.get(key):
                raise BuildError("%s: front matter has no %s" % (where, key))
        unknown = set(meta) - {"title", "description", "languages", "related", "cwe"}
        if unknown:
            raise BuildError("%s: unknown front matter keys %s" % (where, sorted(unknown)))
        meta["languages"] = [x.strip() for x in meta["languages"].split(",") if x.strip()]
        meta["related"] = [x.strip() for x in meta["related"].split(",") if x.strip()]
        meta["cwe"] = [x.strip() for x in meta.get("cwe", "").split(",") if x.strip()]
        bad = [x for x in meta["languages"] if x not in LANGUAGES]
        if bad:
            raise BuildError("%s: languages not on the list: %s" % (where, bad))
        bad = [x for x in meta["related"] if x not in self.rules or x == name]
        if bad:
            raise BuildError("%s: related rules that do not exist (or the rule itself): %s" % (where, bad))
        bad = [x for x in meta["cwe"] if x not in self.cwe]
        if bad:
            raise BuildError("%s: CWE ids without a title in src/cwe.json: %s" % (where, bad))
        intro, parts = md.sections(body)
        titles = [t for t, _ in parts]
        order = [t for t in RULE_SECTIONS if t in titles]
        if titles != order:
            raise BuildError("%s: sections must be a selection of %s in that order, found %s" % (where, RULE_SECTIONS, titles))
        rule = self.rules[name]
        needed = RULE_REQUIRED["marker" if rule["marker"] else rule["kind"]]
        missing = [t for t in needed if t not in titles]
        if missing:
            raise BuildError("%s: a %s rule needs the sections %s" % (where, rule["kind"], missing))
        if not intro.strip():
            raise BuildError("%s: no opening paragraph" % where)
        return meta, body

    def build_rules(self) -> None:
        index_url = "/weak-crypto-scan/rules/"
        crumbs = [("Home", "/"), (self.tool["name"], self.tool["path"]), ("Rules", index_url)]
        names = list(self.rules)
        extra = sorted(f[:-3] for f in os.listdir(os.path.join(SRC, "rules")) if f.endswith(".md") and f[:-3] not in self.rules)
        if extra:
            raise BuildError("src/rules has pages for rules that do not exist: %s" % extra)
        loaded = {name: self.load_rule_page(name) for name in names}
        self.rule_meta = {name: loaded[name][0] for name in names}
        scanner = "skills/weak-crypto-scan/scripts/scan_weak_crypto.py"
        scanner_src = "%s/%s" % (self.vars["blob"], scanner)

        for index, name in enumerate(names):
            rule = self.rules[name]
            meta, body_md = loaded[name]
            url = self.rule_url[name]
            chapter = self.rule_chapter[name]
            opts = self.options(url, own_rule=name)
            found = opts.found
            # The references close the page, after the parts that are generated from the rule pack.
            main_md, mark, refs_md = self.fill(body_md).partition("\n## References\n")
            body = [md.render(main_md, opts)]

            if not rule["marker"]:
                opts.headings.append((2, "what-the-rule-matches", "What the rule matches"))
                body.append('<h2 id="what-the-rule-matches">What the rule matches</h2>')
                body.append("<p>These lines come from the scanner's self-test, which runs on every release with "
                            "both regex engines. The rule has to match each line in the first block%s.</p>" % (
                                " and leave each line in the second block alone" if rule["nomatch"] else ""))
                body.append('<p class="sample-label">Matched</p>\n<pre class="samples" tabindex="0"><code>%s</code></pre>'
                            % esc("\n".join(rule["match"])))
                if rule["nomatch"]:
                    body.append('<p class="sample-label">Left alone</p>\n<pre class="samples" tabindex="0"><code>%s</code></pre>'
                                % esc("\n".join(rule["nomatch"])))
                body.append("<details>\n<summary>The pattern</summary>\n<pre class=\"regex\" tabindex=\"0\"><code>%s</code></pre>\n"
                            "<p>A regular expression, as it stands in the rule pack of version %s. "
                            "<code>&lt;Q&gt;</code> stands for one quote character: <code>'</code>, <code>\"</code> "
                            "or a backtick. The scanner runs it with <code>git grep -P</code> or with Python's "
                            "<code>re</code> module, and both give the same hits on the sample lines above.</p>\n</details>"
                            % (esc(rule["regex"]), esc(self.vars["version"])))
                opts.headings.append((2, "run-this-rule-alone", "Run this rule alone"))
                body.append('<h2 id="run-this-rule-alone">Run this rule alone</h2>')
                body.append('<pre data-lang="bash" tabindex="0"><code class="language-bash">%s</code></pre>' % esc(
                    "python3 %s ~/work/services --rules %s --out /tmp/%s-hits.tsv" % (scanner, name, rule_slug(name))))
                body.append("<p>Or pick its rows out of a scan you already have. The rule name is the second "
                            "column of the output file:</p>")
                body.append('<pre data-lang="bash" tabindex="0"><code class="language-bash">%s</code></pre>' % esc(
                    "awk -F'\\t' '$2 == \"%s\"' /tmp/weak-crypto-findings.tsv" % name))
                found.append(("/weak-crypto-scan/usage/", ""))
                body.append('<p>All options are on the page <a href="/weak-crypto-scan/usage/">Use the scanner</a>.</p>')

            opts.headings.append((2, "related-rules", "Related rules"))
            body.append('<h2 id="related-rules">Related rules</h2>')
            body.append(self.rule_table(meta["related"], found, "Related rules"))
            found.append(chapter["target"])
            found.append((index_url, "about-these-pages"))
            instead = ""
            # Not on the two markers or the two "good" rules (a hit of those is not something to replace), and not
            # on the rules that site.json lists under no_instead_link: the table has no row for their subject.
            if not rule["marker"] and rule["kind"] != "good" and name not in self.cfg.get("no_instead_link", []):
                instead_label, instead_url = self.guide_extra[0]
                found.append((instead_url, ""))
                lead = ("If a hit turns out to be a weak choice, the common replacements are in one table"
                        if rule["kind"] == "inventory" else "Replacements for the common weak choices are in one table")
                instead = ' %s: <a href="%s">%s</a>.' % (lead, instead_url, esc(instead_label))
            body.append('<p>How to judge hits of this group of rules: <a href="%s">%s</a> in the triage guide.%s</p>' % (
                chapter["url"], esc(chapter["group"]), instead))
            if mark:
                body.append(md.render("## References\n" + refs_md, opts))

            facts = [("Kind", "%s %s" % (self.badge(rule["kind"]), esc(self.cfg["kinds"][rule["kind"]]))),
                     ("What a hit means", esc(rule["meaning"])),
                     ("Languages", esc(", ".join(meta["languages"]))),
                     ("Rule group", '<a href="%s">%s</a>' % (chapter["url"], esc(chapter["group"])))]
            if meta["cwe"]:
                links = []
                for ident in meta["cwe"]:
                    target = "https://cwe.mitre.org/data/definitions/%s.html" % ident.split("-")[1]
                    self.external.setdefault(target, set()).add(url)
                    links.append('<a href="%s">%s</a>: %s' % (target, esc(ident), esc(self.cwe[ident])))
                facts.append(("Weakness", "<br>".join(links)))
            if rule["marker"]:
                facts[0] = ("Kind", "%s a marker the scanner adds itself, not a rule of the pack" % self.badge(rule["kind"]))
            head = '<dl class="facts">\n%s\n</dl>' % "\n".join(
                "<div><dt>%s</dt><dd>%s</dd></div>" % (label, value) for label, value in facts)

            before = names[index - 1] if index else None
            after = names[index + 1] if index + 1 < len(names) else None
            pager = ((before, self.rule_url[before]) if before else ("All rules", index_url),
                     (after, self.rule_url[after]) if after else None)
            toc = [(ident, inner) for level, ident, inner in opts.headings if level == 2]
            self.add(Page(
                url, meta["title"], meta["description"], "\n".join(body),
                h1='<span class="rule-id">%s</span><span class="visually-hidden">: </span>%s' % (
                    esc(name), esc(meta["title"])),
                head_extra=head, kind="rule", crumbs=crumbs, crumb_label=name, nav_url=index_url, toc=toc,
                source="%s/blob/main/src/rules/%s.md" % (self.cfg["site_repo"], name), pager=pager), found)
        self.external.setdefault(scanner_src, set()).add(index_url)

        # The index: every rule, by group.
        opts = self.options(index_url)
        found = opts.found
        count = len(self.pack["rules"])
        body = ["<p class=\"lead\">The scanner runs %d rules, each a regular expression with a name, a kind and a "
                "one-line meaning. This page lists them by group. Each rule has a page of its own that says what a "
                "hit looks like, when it matters and what to do about it.</p>" % count]
        kinds = "\n".join("<tr><td>%s</td><td>%s</td><td class=\"right\">%d</td></tr>" % (
            self.badge(kind), esc(text), sum(1 for r in self.pack["rules"] if r["kind"] == kind))
            for kind, text in self.cfg["kinds"].items())
        body.append('<h2 id="kinds">The four kinds</h2>\n<p>The kind says how much reading a hit needs.</p>\n'
                    '<div class="table-wrap" role="group" aria-label="Table: Kind; Meaning; Rules" tabindex="0"><table>\n'
                    '<thead><tr><th scope="col">Kind</th><th scope="col">Meaning</th>'
                    '<th scope="col" class="right">Rules</th></tr></thead>\n<tbody>\n%s\n</tbody>\n</table></div>' % kinds)
        toc = [("kinds", "The four kinds")]
        for chapter in self.chapters:
            found.append(chapter["target"])
            ident = chapter["slug"]
            toc.append((ident, esc(chapter["group"])))
            body.append('<h2 id="%s">%s</h2>' % (ident, esc(chapter["group"])))
            body.append('<p>How to judge these hits: <a href="%s">%s</a>.</p>' % (chapter["url"], esc(chapter["title"])))
            body.append(self.rule_table(chapter["rules"], found, "Rules: %s" % chapter["group"]))
        toc.append(("about-these-pages", "About these pages"))
        body.append(md.render(self.fill(read(os.path.join(SRC, "pages", "_rules_about.md"))), opts))
        self.add(Page(
            index_url, "The %d rules of weak-crypto-scan: what each one looks for" % count,
            "All %d rules of weak-crypto-scan by group, with kind and meaning: hashing, ciphers, keys, randomness, "
            "JWT, signatures, public-key crypto and transport." % count,
            "\n".join(body), h1="The %d rules of weak-crypto-scan" % count, kind="doc", crumbs=crumbs[:2],
            crumb_label="Rules", toc=toc,
            source="%s/%s" % (self.vars["blob"], scanner), pager=(None, (names[0], self.rule_url[names[0]]))), found)

    # -- pages written by hand ----------------------------------------------------------------------

    def directive(self, page_url: str, found: list):
        def run(name: str, args: str) -> str:
            if name == "demo-figure":
                return ('<figure class="demo">\n<img src="/assets/demo.svg" width="870" height="752" alt="Terminal session. '
                        "The scanner reads a small demo project and reports 18 raw hits from 15 rules, among them "
                        "HASH_MD5, HASH_SHA1, CIPHER_NOIV, ECB, RSA, KEY_SIZE, MATH_RANDOM, JWT_DECODE, TLS_OFF, PRIVKEY, "
                        "SECRET_DEFAULT and HARD_KEY. A second command lists the eight lines matched by rules of the kind "
                        'weak, each with file, line number and code, and with two made-up secret values masked.">\n'
                        "<figcaption>Real output for <code>demo/legacy-app</code>, a small project in the repository "
                        "that is vulnerable on purpose. Two lines are cut short.</figcaption>\n</figure>")
            if name == "chapter-list":
                items = []
                for chapter in self.chapters:
                    found.append(chapter["target"])
                    items.append('<li><a href="%s">%s</a></li>' % (chapter["url"], esc(chapter["group"])))
                return '<ul class="columns">\n%s\n</ul>' % "\n".join(items)
            if name == "rules":
                names = args.split()
                unknown = [n for n in names if n not in self.rules]
                if unknown:
                    raise BuildError("%s: {{rules}} names unknown rules %s" % (page_url, unknown))
                return self.rule_table(names, found)
            if name == "exclude-list":
                return '<p class="code-list">%s</p>' % " ".join(
                    "<code>%s</code>" % esc(x) for x in self.pack["default_excludes"])
            raise BuildError("%s: unknown directive {{%s}}" % (page_url, name))
        return run

    def build_pages(self) -> None:
        top = os.path.join(SRC, "pages")
        for folder, _, files in sorted(os.walk(top)):
            for file in sorted(files):
                if not file.endswith(".md") or file.startswith("_"):
                    continue
                rel = os.path.relpath(os.path.join(folder, file), top).replace(os.sep, "/")
                stem = rel[:-3]
                if stem == "404":
                    url = "/404.html"
                elif stem == "index":
                    url = "/"
                elif stem.endswith("/index"):
                    url = "/%s/" % stem[:-6]
                else:
                    url = "/%s/" % stem
                meta, body_md = md.split_front_matter(read(os.path.join(folder, file)))
                for key in ("title", "description"):
                    if not meta.get(key):
                        raise BuildError("src/pages/%s: front matter has no %s" % (rel, key))
                opts = self.options(url)
                opts.directive = self.directive(url, opts.found)
                body = md.render(self.fill(body_md), opts)
                if body.startswith("<p>"):
                    body = '<p class="lead">' + body[3:]
                toc = [(ident, inner) for level, ident, inner in opts.headings if level == 2]
                kind = meta.get("kind", "doc")
                crumbs = []
                if kind == "doc" and url != self.tool["path"]:
                    crumbs = [("Home", "/"), (self.tool["name"], self.tool["path"])]
                elif kind == "doc":
                    crumbs = [("Home", "/")]
                self.add(Page(
                    url, self.fill(meta["title"]), self.fill(meta["description"]), body,
                    h1=md.inline(self.fill(meta["h1"]), md.Options()) if meta.get("h1") else None,
                    kind=kind, crumbs=crumbs, crumb_label=meta.get("crumb") or meta["title"],
                    toc=toc if meta.get("toc", "yes") != "no" else [],
                    full_title=self.fill(meta["full_title"]) if meta.get("full_title") else None,
                    source="%s/blob/main/src/pages/%s" % (self.cfg["site_repo"], rel)), opts.found)

    def build_changelog(self) -> None:
        url = "/weak-crypto-scan/changelog/"
        text = read(os.path.join(UPSTREAM, "CHANGELOG.md"))
        for old, new in [("# Changelog\n", ""),
                         ("[releases page](../../releases)", "[releases page](%s/releases)" % self.tool["repo"])]:
            if text.count(old) != 1:
                raise BuildError("CHANGELOG.md: expected exactly one %r" % old)
            text = text.replace(old, new)
        opts = self.options(url)
        body = md.render(text, opts)
        toc = [(ident, inner) for level, ident, inner in opts.headings if level == 2]
        self.add(Page(
            url, "weak-crypto-scan changelog: rules and options by release",
            "What changed in each release of weak-crypto-scan: the scanner's rules and options, "
            "the Claude skill and the repository around them.", body, h1="weak-crypto-scan changelog", kind="doc",
            crumbs=[("Home", "/"), (self.tool["name"], self.tool["path"])], crumb_label="Changelog", toc=toc,
            source="%s/blob/main/CHANGELOG.md" % self.tool["repo"]), opts.found)

    def build_example(self) -> None:
        """One report from the repository's examples, with the notes of the review it went through."""
        url = "/weak-crypto-scan/example-report/"
        report = read(os.path.join(UPSTREAM, "example-report.md"))
        readme = read(os.path.join(UPSTREAM, "examples-README.md"))
        meta, intro = md.split_front_matter(read(os.path.join(SRC, "pages", "_example_intro.md")))
        first, _, rest = report.partition("\n")
        if first != "# Weak cryptography review: shop-api":
            raise BuildError("example-report.md: the first line changed")
        # What the introduction says about the report comes from the examples' README. When that changes,
        # the introduction (src/pages/_example_intro.md) has to be read again.
        for fact in ("5 December 2026 by Claude Fable 5.2, with an earlier version of the skill", "22 files of Node.js",
                     "41 raw hits became 8 findings", "(20 of 20,", "all 55 in the shop-api report",
                     "but not the skill", "The request, in short",
                     "\"We have a pen test coming up in two weeks. Tell me where we're using weak or outdated crypto, "
                     "with what to fix first.\""):
            if fact not in readme:
                raise BuildError("examples-README.md no longer says %r: check src/pages/_example_intro.md" % fact)
        notes = re.search(r"\*\*shop-api report\*\*\n\n((?:- .*\n)+)", readme)
        if not notes:
            raise BuildError("examples-README.md: no notes on the shop-api report")

        opts = self.options(url)

        def directive(name: str, args: str) -> str:
            if name != "example-notes":
                raise BuildError("%s: unknown directive {{%s}}" % (url, name))
            return md.render(notes.group(1), opts)

        opts.directive = directive
        # The report comes straight after the introduction; how it was checked follows the report.
        marker = "\n## How the report was checked\n"
        head, found_marker, tail = intro.partition(marker)
        if not found_marker:
            raise BuildError("src/pages/_example_intro.md: no section 'How the report was checked'")
        body = md.render(self.fill(head), opts)
        if body.startswith("<p>"):
            body = '<p class="lead">' + body[3:]
        body += '\n<div class="report">\n<p class="sample-label">The report, as it was written</p>\n%s\n</div>' % (
            md.render(rest, opts))
        body += '\n<div class="report">\n%s\n</div>' % md.render(self.fill(marker.lstrip("\n") + tail), opts)
        toc = [(ident, inner) for level, ident, inner in opts.headings if level == 2]
        source = "%s/examples/shop-api-crypto-review.md" % self.vars["blob"]
        self.external.setdefault(source, set()).add(url)
        self.add(Page(
            url, meta["title"], meta["description"], body, h1=meta.get("h1"), kind="doc",
            crumbs=[("Home", "/"), (self.tool["name"], self.tool["path"])], crumb_label=meta.get("crumb") or meta["title"],
            toc=toc, source=source), opts.found)

    # -- output -------------------------------------------------------------------------------------

    def title_of(self, page: Page) -> str:
        if page.full_title:
            return page.full_title
        if page.kind == "home" or self.tool["name"] in page.title:
            return page.title
        full = "%s | %s" % (page.title, self.tool["name"])
        return full if len(full) <= TITLE_LIMIT else page.title

    def sidebar(self, page: Page) -> str:
        out = []
        for group in self.cfg["nav"]:
            items = []
            for item in group["items"]:
                current = item["url"] == page.url
                active = item["url"] == page.nav_url or (
                    item.get("children") == "chapters" and page.kind == "guide")
                cls = ' class="active"' if active and not current else ""
                mark = ' aria-current="page"' if current else ""
                label = esc(item["label"])
                if item["url"] == "/weak-crypto-scan/rules/":
                    label += ' <span class="count">%d</span>' % len(self.pack["rules"])
                sub = ""
                if item.get("children") == "chapters" and page.kind == "guide":
                    subs = []
                    entries = [(c["group"], c["url"]) for c in self.chapters if not c["inline"]] + self.guide_extra
                    for label_, target in entries:
                        here = ' aria-current="page"' if target == page.url else ""
                        subs.append('<li><a href="%s"%s>%s</a></li>' % (target, here, esc(label_)))
                    sub = "\n<ul>\n%s\n</ul>" % "\n".join(subs)
                items.append('<li><a href="%s"%s%s>%s</a>%s</li>' % (item["url"], cls, mark, label, sub))
            out.append('<p class="nav-heading">%s</p>\n<ul>\n%s\n</ul>' % (esc(group["heading"]), "\n".join(items)))
        out.append('<p class="nav-heading">Project</p>\n<ul>\n'
                   '<li><a href="%s">Source on GitHub</a></li>\n'
                   '<li><a href="%s/releases">Releases</a></li>\n'
                   '<li><a href="%s/issues">Report a problem</a></li>\n</ul>' % (
                       attr(self.tool["repo"]), attr(self.tool["repo"]), attr(self.tool["repo"])))
        return "\n".join(out)

    def json_ld(self, page: Page) -> str:
        org = {"@type": "Organization", "name": self.cfg["site_name"], "url": self.base + "/"}
        site = {"@type": "WebSite", "name": self.cfg["site_name"], "url": self.base + "/"}
        blocks = []
        url = self.base + page.url
        if page.kind == "home":
            blocks.append(dict(site, **{"@context": "https://schema.org", "description": page.description,
                                        "inLanguage": self.cfg["lang"], "publisher": org}))
        elif page.kind != "error":
            trail = page.crumbs + [(page.crumb_label, page.url)]
            blocks.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": label, "item": self.base + target}
                for i, (label, target) in enumerate(trail)]})
            if page.url == self.tool["path"]:
                person = self.cfg["maintainer"]
                blocks.append({
                    "@context": "https://schema.org", "@type": "SoftwareSourceCode", "name": self.tool["name"],
                    "description": self.tool["summary"], "url": url, "codeRepository": self.tool["repo"],
                    "programmingLanguage": "Python", "runtimePlatform": "Python 3.9 or newer",
                    "license": "https://spdx.org/licenses/MIT.html", "version": self.vars["version"],
                    "author": {"@type": "Person", "name": person["name"], "url": person["url"]},
                    "publisher": org})
            else:
                blocks.append({
                    "@context": "https://schema.org", "@type": "TechArticle", "headline": page.title,
                    "description": page.description, "url": url, "mainEntityOfPage": url,
                    "inLanguage": self.cfg["lang"], "dateModified": page.lastmod, "author": org, "publisher": org,
                    "isPartOf": site,
                    "about": {"@type": "SoftwareSourceCode", "name": self.tool["name"],
                              "codeRepository": self.tool["repo"]}})
        return "\n".join('<script type="application/ld+json">%s</script>' % json.dumps(
            block, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") for block in blocks)

    def render(self, page: Page) -> str:
        cfg = self.cfg
        url = self.base + page.url
        title = self.title_of(page)
        image = cfg["social_image"]
        head = [
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            "<title>%s</title>" % esc(title),
            '<meta name="description" content="%s">' % attr(page.description),
            '<meta http-equiv="Content-Security-Policy" content="%s">' % attr(CSP),
            '<meta name="color-scheme" content="light dark">',
        ]
        if page.kind == "error":
            head.append('<meta name="robots" content="noindex">')
        else:
            head.append('<link rel="canonical" href="%s">' % attr(url))
        if page.kind == "home":
            if cfg["verification"].get("google"):
                head.append('<meta name="google-site-verification" content="%s">' % attr(cfg["verification"]["google"]))
            if cfg["verification"].get("bing"):
                head.append('<meta name="msvalidate.01" content="%s">' % attr(cfg["verification"]["bing"]))
        head += [
            '<link rel="stylesheet" href="/assets/%s">' % self.css_name,
            '<link rel="icon" href="/favicon.ico" sizes="32x32">',
            '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">',
            '<link rel="icon" href="/assets/favicon-96.png" sizes="96x96" type="image/png">',
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        ]
        if page.kind != "error":
            head += [
                '<meta property="og:title" content="%s">' % attr(page.title),
                '<meta property="og:description" content="%s">' % attr(page.description),
                '<meta property="og:type" content="%s">' % ("website" if page.kind == "home" or page.url == self.tool["path"] else "article"),
                '<meta property="og:url" content="%s">' % attr(url),
                '<meta property="og:site_name" content="%s">' % attr(cfg["site_name"]),
                '<meta property="og:image" content="%s/assets/%s">' % (self.base, image["file"]),
                '<meta property="og:image:width" content="%d">' % image["width"],
                '<meta property="og:image:height" content="%d">' % image["height"],
                '<meta property="og:image:alt" content="%s">' % attr(image["alt"]),
                '<meta name="twitter:card" content="summary_large_image">',
                self.json_ld(page),
            ]

        tool = self.tool
        header = (
            '<a class="skip" href="#main">Skip to the content</a>\n'
            '<header class="site-header">\n<div class="wrap">\n'
            '<a class="brand" href="/"><img src="/assets/favicon.svg" width="22" height="22" alt="">%s</a>\n'
            '<nav class="top-nav" aria-label="Site">\n'
            '<a href="%s">%s</a>\n<a href="/weak-crypto-scan/rules/">Rules</a>\n'
            '<a href="/weak-crypto-scan/guide/">Triage guide</a>\n<a href="%s">GitHub</a>\n</nav>\n'
            '%s</div>\n</header>' % (
                esc(cfg["site_name"]), tool["path"], esc(tool["name"]), attr(tool["repo"]),
                '<a class="menu-link" href="#site-nav">Menu</a>\n' if page.kind not in ("home", "error") else ""))

        person = cfg["maintainer"]
        footer = (
            '<footer class="site-footer">\n<div class="wrap">\n'
            '<p><a href="%s">%s</a> is free software under the <a href="%s">MIT licence</a>. '
            'Maintained by <a href="%s">@%s</a>.</p>\n'
            "<p>This site sets no cookies and runs no scripts or analytics. It is hosted on GitHub Pages, "
            'and <a href="https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection">'
            "GitHub logs visitors' IP addresses</a>. "
            'The pages are built from <a href="%s">this repository</a>.</p>\n</div>\n</footer>' % (
                attr(tool["repo"]), esc(tool["name"]), attr(tool["licence_url"]), attr(person["url"]),
                esc(person["handle"]), attr(cfg["site_repo"])))

        crumbs = ""
        if page.crumbs:
            items = ['<li><a href="%s">%s</a></li>' % (target, esc(label)) for label, target in page.crumbs]
            items.append('<li aria-current="page">%s</li>' % esc(page.crumb_label))
            crumbs = '<nav class="breadcrumb" aria-label="Breadcrumb">\n<ol>\n%s\n</ol>\n</nav>\n' % "\n".join(items)
        toc = ""
        if len(page.toc) >= 3:
            toc = ('<nav class="toc" aria-label="On this page">\n<p class="toc-title">On this page</p>\n<ul>\n%s\n</ul>\n</nav>\n'
                   % "\n".join('<li><a href="#%s">%s</a></li>' % (ident, inner) for ident, inner in page.toc))
        pager = ""
        before, after = page.pager
        if before or after:
            pager = '<nav class="pager" aria-label="Previous and next page">\n%s%s</nav>\n' % (
                '<a class="prev" href="%s"><span>Previous</span>%s</a>\n' % (before[1], esc(before[0])) if before else "<span></span>\n",
                '<a class="next" href="%s"><span>Next</span>%s</a>\n' % (after[1], esc(after[0])) if after else "")
        meta = ""
        if page.kind not in ("error",):
            bits = ['Last changed <time datetime="%s">%s</time>' % (page.lastmod, long_date(page.lastmod))]
            if page.kind != "home":
                bits.append("describes weak-crypto-scan %s" % esc(self.vars["version"]))
            if page.source:
                bits.append('<a href="%s">source of this page</a>' % attr(page.source))
            if page.kind == "rule":
                bits.append('<a href="/weak-crypto-scan/rules/#about-these-pages">how these pages are written</a>')
            meta = '<p class="page-meta">%s</p>\n' % " · ".join(bits)

        article = (
            '<article class="doc%s">\n<header class="doc-head">\n<h1>%s</h1>\n%s</header>\n%s'
            '<div class="prose">\n%s\n</div>\n</article>\n' % (
                " has-toc" if toc else "", page.h1, page.head_extra + "\n" if page.head_extra else "", toc, page.body))
        if page.kind in ("home", "error"):
            layout = '<main id="main" class="plain">\n%s%s</main>' % (article, meta)
        else:
            layout = ('<div class="layout">\n<main id="main">\n%s%s%s%s</main>\n'
                      '<nav id="site-nav" class="sidebar" aria-label="%s">\n%s\n</nav>\n</div>' % (
                          crumbs, article, pager, meta, attr(tool["name"]), self.sidebar(page)))
        return ("<!doctype html>\n<html lang=\"%s\">\n<head>\n%s\n</head>\n<body class=\"kind-%s\">\n%s\n%s\n%s\n</body>\n</html>\n"
                % (cfg["lang"], "\n".join(h for h in head if h), page.kind, header, layout, footer))

    def write_all(self) -> None:
        if os.path.basename(OUT) != "docs" or os.path.dirname(OUT) != ROOT:
            raise BuildError("refusing to clear %s" % OUT)
        if os.path.islink(OUT) or (os.path.lexists(OUT) and not os.path.isdir(OUT)):
            raise BuildError("docs is %s, not a folder: refusing to clear it"
                             % ("a symbolic link" if os.path.islink(OUT) else "a file"))
        plan = self.prepare()
        try:
            self.write_out(plan)
        except (OSError, ValueError) as err:
            raise BuildError("%s: %s. docs/ may be incomplete now: put that right and build again"
                             % (where_of(err, "a file or folder in docs/"), why(err))) from None

    def prepare(self) -> list:
        """Work out every file of the site in memory, so that a build that fails here leaves docs/ as it was.

        Returns the files in the order they are written, as (path, text) or, for a file carried as it is,
        (path, bytes). The plan has passed check_plan."""
        plan = []

        def put(path: str, data) -> None:
            plan.append((os.path.normpath(path), data))

        css = read(os.path.join(SRC, "static", "site.css"))
        self.css_name = "site.%s.css" % hashlib.sha256(css.encode("utf-8")).hexdigest()[:10]
        assets = os.path.join(OUT, "assets")
        put(os.path.join(assets, self.css_name), css)
        for name in sorted(os.listdir(os.path.join(SRC, "static"))):
            if name != "site.css" and not name.startswith("."):
                put(os.path.join(assets, name), read_bytes(os.path.join(SRC, "static", name)))
        put(os.path.join(assets, "demo.svg"), read_bytes(os.path.join(UPSTREAM, "demo.svg")))
        root = os.path.join(SRC, "root")
        for name in sorted(os.listdir(root)):
            if name != ".DS_Store":
                put(os.path.join(OUT, name), read_bytes(os.path.join(root, name)))
        put(os.path.join(OUT, ".nojekyll"), "")

        # Dates: a page keeps its date until its content changes.
        known = read_json(LASTMOD) if os.path.exists(LASTMOD) else {}
        if not (isinstance(known, dict) and all(
                isinstance(entry, dict) and isinstance(entry.get("hash"), str) and is_date(entry.get("date"))
                for entry in known.values())):
            raise BuildError("src/lastmod.json is not in the form the build writes: restore it from the "
                             "repository, or delete it and every page gets the date of this build")
        record = {}
        for page in self.pages:
            digest = page.digest()
            old = known.get(page.url)
            page.lastmod = old["date"] if old and old["hash"] == digest else self.date
            record[page.url] = {"hash": digest, "date": page.lastmod}
        put(LASTMOD, json.dumps(record, indent=1, sort_keys=True) + "\n")

        for page in self.pages:
            put(os.path.join(OUT, page.path), self.render(page))
        listed = [p for p in self.pages if p.kind != "error"]
        put(os.path.join(OUT, "sitemap.xml"),
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n'
            % "\n".join("<url><loc>%s%s</loc><lastmod>%s</lastmod></url>" % (self.base, esc(p.url), p.lastmod)
                        for p in listed))
        put(os.path.join(OUT, "robots.txt"), "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % self.base)
        put(os.path.join(OUT, "llms.txt"), self.llms_txt())
        put(os.path.join(WORK, "build.json"), json.dumps({
            "pages": [{"url": p.url, "title": self.title_of(p), "description": p.description, "kind": p.kind,
                       "lastmod": p.lastmod, "links": sorted(set(p.links))} for p in self.pages],
            "external": {link: sorted(pages) for link, pages in sorted(self.external.items())},
        }, indent=1) + "\n")
        check_plan(plan)
        return plan

    def write_out(self, plan: list) -> None:
        """Clear docs/ and write the files of the plan. Nothing else in the build writes."""
        if os.path.isdir(OUT):
            shutil.rmtree(OUT)
        for path, data in plan:
            write(path, data)

    def llms_txt(self) -> str:
        by_url = {p.url: p for p in self.pages}

        def line(url: str, label: str = None) -> str:
            page = by_url[url]
            return "- [%s](%s%s): %s" % (label or page.title, self.base, url, page.description)

        tool = self.tool
        out = ["# %s" % tool["name"], "",
               "> %s A single Python file with no dependencies runs %s regular-expression rules over any branch, tag or "
               "commit of one or many git repositories, without checking anything out, and writes the raw hits as "
               "tab-separated text. A skill for Claude turns those hits into verified findings." % (
                   tool["summary"], self.vars["rules"]), "",
               "Raw hits are leads, not findings: most are harmless until someone has read the code around them. "
               "The scanner does no data-flow analysis and reads one commit, not git history. It is not a replacement "
               "for a SAST tool, a secret scanner or a dependency scanner. This file describes version %s. "
               "Licence: MIT. Source: %s" % (self.vars["version"], tool["repo"]), "",
               "## Start here", ""]
        def lines(urls) -> list:
            return [line(u) for u in urls if u in by_url]

        out += lines(["/weak-crypto-scan/", "/weak-crypto-scan/install/", "/weak-crypto-scan/usage/",
                      "/weak-crypto-scan/claude-skill/", "/weak-crypto-scan/example-report/", "/weak-crypto-scan/ci/"])
        out += ["", "## Reference", "", line("/weak-crypto-scan/rules/"), line("/weak-crypto-scan/guide/")]
        out += [line(c["url"]) for c in self.chapters if not c["inline"]]
        out += [line(u) for _, u in self.guide_extra]
        out += ["", "## Background", ""]
        out += lines(["/weak-crypto-scan/crypto-inventory/", "/weak-crypto-scan/migrate-password-hashes/",
                      "/weak-crypto-scan/compare/", "/weak-crypto-scan/faq/", "/weak-crypto-scan/changelog/"])
        out += ["", "## Rules", ""]
        for name, rule in self.rules.items():
            label = "marker added by the scanner" if rule["marker"] else "%s rule" % rule["kind"]
            out.append("- [%s](%s%s): %s. %s" % (name, self.base, self.rule_url[name], label,
                                                 self.rule_meta[name]["description"]))
        out += ["", "## Optional", ""]
        for label, rel, note in (
                ("Triage guide as one Markdown file", "skills/weak-crypto-scan/references/triage.md",
                 "the text of the guide pages above, in one file"),
                ("SKILL.md", "skills/weak-crypto-scan/SKILL.md", "the steps the skill makes Claude follow"),
                ("README", "README.md", "the repository's own introduction"),
                ("Changelog", "CHANGELOG.md", "what changed in each release")):
            link = "%s/%s" % (self.vars["raw"], rel)
            self.external.setdefault(link, set()).add("/llms.txt")
            out.append("- [%s](%s): %s" % (label, link, note))
        return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=datetime.date.today().isoformat(),
                    help="the date for pages whose content changed (default: today)")
    args = ap.parse_args()
    if not is_date(args.date):
        ap.error("--date wants a date that exists, as YYYY-MM-DD")
    try:
        site = Site(args.date)
        site.load_triage()
        site.build_pages()
        site.build_rules()
        site.build_guide()
        site.build_changelog()
        site.build_example()
        site.write_all()
    except (BuildError, ValueError) as err:
        print("build failed: %s" % err, file=sys.stderr)
        return 1
    except OSError as err:
        print("build failed: %s: %s" % (where_of(err, "a file"), why(err)), file=sys.stderr)
        return 1
    print("built %d pages into docs/ (weak-crypto-scan %s, %d rules, stylesheet %s)" % (
        len(site.pages), site.vars["version"], len(site.pack["rules"]), site.css_name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
