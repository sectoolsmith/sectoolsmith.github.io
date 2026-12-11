"""A small Markdown-to-HTML converter for the subset this site uses.

Standard library only. It supports what the site's sources contain and nothing
else: headings, paragraphs, bullet and numbered lists (nested), tables, fenced
code, block quotes, rules, and inline code, bold, italics and links. Raw HTML
in the source is escaped, never passed through.

Two hooks let the caller add site behaviour:
  link(url)       -> the href to write (raise ValueError to reject a link)
  code(text)      -> HTML for an inline code span, or None for the default
  directive(name, args) -> HTML for a line of the form {{name args}}
"""
from __future__ import annotations

import html
import re

ESCAPABLE = set("\\`*_{}[]()#+-.!|<>~\"'$&:;=?@^/,")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(\s+)(.*)$")
FENCE_RE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})\s*([\w+#.-]*)\s*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
RULE_RE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
DIRECTIVE_RE = re.compile(r"^\{\{([a-z][a-z0-9-]*)((?:\s+[^{}]*)?)\}\}\s*$")
AUTOLINK_RE = re.compile(r"<(https?://[^\s<>]+)>")


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def attr(text: str) -> str:
    return html.escape(text, quote=True)


def slugify(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "section"


class Options:
    def __init__(self, link=None, code=None, directive=None, heading_offset=0, heading_ids=True):
        self.link = link or (lambda url: url)
        self.code = code or (lambda text: None)
        self.directive = directive
        self.heading_offset = heading_offset
        self.heading_ids = heading_ids
        self.ids: dict = {}
        self.headings: list = []     # (level, id, html) of every heading rendered

    def unique_id(self, base: str) -> str:
        n = self.ids.get(base, 0)
        self.ids[base] = n + 1
        return base if n == 0 else "%s-%d" % (base, n + 1)


# ---------------------------------------------------------------------------
# Inline
# ---------------------------------------------------------------------------

def _code_span(s: str, i: int):
    """s[i] is a backtick. Returns (content, end) or None when the span is not closed."""
    n = 0
    while i + n < len(s) and s[i + n] == "`":
        n += 1
    j = i + n
    while True:
        k = s.find("`" * n, j)
        if k < 0:
            return None
        end = k + n
        if end < len(s) and s[end] == "`":      # a longer run: not our closer
            while end < len(s) and s[end] == "`":
                end += 1
            j = end
            continue
        content = s[i + n:k]
        if len(content) >= 2 and content[0] == " " and content[-1] == " " and content.strip():
            content = content[1:-1]
        return content, end


def _find_closing(s: str, start: int, delim: str) -> int:
    """Index of the next `delim` at or after start, skipping code spans and escapes. -1 if none."""
    i = start
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            i += 2
            continue
        if c == "`":
            span = _code_span(s, i)
            if span:
                i = span[1]
                continue
            while i < len(s) and s[i] == "`":
                i += 1
            continue
        if s.startswith(delim, i):
            if delim == "*" and s.startswith("**", i):   # a bold marker is not an italics closer
                i += 2
                continue
            return i
        i += 1
    return -1


def _matching_bracket(s: str, i: int) -> int:
    """s[i] is '['. Index of the matching ']', or -1."""
    depth = 0
    j = i
    while j < len(s):
        c = s[j]
        if c == "\\" and j + 1 < len(s):
            j += 2
            continue
        if c == "`":
            span = _code_span(s, j)
            if span:
                j = span[1]
                continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


def _link_target(s: str, i: int):
    """s[i] is '('. Returns (url, end) with balanced brackets in the URL, or None."""
    depth = 0
    j = i
    while j < len(s):
        c = s[j]
        if c in " \t\n" or c == "<":
            return None
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return None


def inline(s: str, opts: Options | None = None, in_link: bool = False) -> str:
    """Inline Markdown to HTML. Inside a link's text the code hook is off, so that it cannot nest links."""
    opts = opts or Options()
    out: list = []
    text: list = []

    def flush():
        if text:
            out.append(esc("".join(text)))
            text.clear()

    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n and s[i + 1] in ESCAPABLE:
            text.append(s[i + 1])
            i += 2
            continue
        if c == "`":
            span = _code_span(s, i)
            if span:
                flush()
                custom = None if in_link else opts.code(span[0])
                out.append(custom if custom is not None else "<code>%s</code>" % esc(span[0]))
                i = span[1]
                continue
        if c == "[" and not in_link:
            close = _matching_bracket(s, i)
            if close > 0 and close + 1 < n and s[close + 1] == "(":
                target = _link_target(s, close + 1)
                if target:
                    flush()
                    out.append('<a href="%s">%s</a>' % (attr(opts.link(target[0])), inline(s[i + 1:close], opts, True)))
                    i = target[1]
                    continue
        if c == "<" and not in_link:
            m = AUTOLINK_RE.match(s, i)
            if m:
                flush()
                out.append('<a href="%s">%s</a>' % (attr(opts.link(m.group(1))), esc(m.group(1))))
                i = m.end()
                continue
        if c == "*":
            double = s.startswith("**", i)
            width = 2 if double else 1
            after = s[i + width] if i + width < n else " "
            before = s[i - 1] if i > 0 else " "
            if not after.isspace() and after != "*" and (double or not before.isalnum()):
                close = _find_closing(s, i + width, "**" if double else "*")
                if close > i + width and not s[close - 1].isspace():
                    flush()
                    tag = "strong" if double else "em"
                    out.append("<%s>%s</%s>" % (tag, inline(s[i + width:close], opts, in_link), tag))
                    i = close + width
                    continue
            if double:                      # a ** that opens nothing is two literal stars
                text.append("**")
                i += 2
                continue
        text.append(c)
        i += 1
    flush()
    return "".join(out)


def plain(s: str) -> str:
    """The text of an inline string without any markup, for titles and descriptions."""
    return html.unescape(re.sub(r"<[^>]+>", "", inline(s)))


# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------

def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _split_row(line: str) -> list:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells, cur, i = [], [], 0
    while i < len(line):
        c = line[i]
        if c == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if c == "`":
            span_end = line.find("`", i + 1)
            # keep a code span whole, but let an escaped pipe inside it become a pipe
            if span_end > 0:
                cur.append(line[i:span_end + 1].replace("\\|", "|"))
                i = span_end + 1
                continue
        if c == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def _starts_block(line: str) -> bool:
    return bool(FENCE_RE.match(line) or HEADING_RE.match(line) or RULE_RE.match(line)
                or LIST_RE.match(line) or line.lstrip().startswith(">") or DIRECTIVE_RE.match(line))


def _list(lines: list, i: int, opts: Options):
    first = LIST_RE.match(lines[i])
    base = len(first.group(1))
    ordered = first.group(2)[0].isdigit()
    start = int(first.group(2)[:-1]) if ordered else None
    items, loose = [], False
    while i < len(lines):
        m = LIST_RE.match(lines[i])
        if not m or len(m.group(1)) != base or m.group(2)[0].isdigit() != ordered:
            break
        content = base + len(m.group(2)) + len(m.group(3))
        item = [m.group(4)]
        i += 1
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                j = i
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and _indent(lines[j]) > base:
                    item.extend([""] * (j - i))
                    i = j
                    continue
                break
            ind = _indent(line)
            if ind <= base:
                break
            item.append(line[min(ind, content):])
            i += 1
        items.append(item)
        j = i
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j > i:
            nxt = LIST_RE.match(lines[j]) if j < len(lines) else None
            if nxt and len(nxt.group(1)) == base and nxt.group(2)[0].isdigit() == ordered:
                loose = True
                i = j
            else:
                break
    parts = []
    for item in items:
        blocks = _blocks(item, opts)
        paragraphs = [b for b in blocks if b[0] == "p"]
        if not loose and blocks and blocks[0][0] == "p" and len(paragraphs) == 1:
            blocks[0] = ("text", blocks[0][1][3:-4])       # drop the <p> wrapper
        parts.append("<li>%s</li>" % "\n".join(b[1] for b in blocks))
    tag = "ol" if ordered else "ul"
    open_tag = "<ol start=\"%d\">" % start if ordered and start not in (None, 1) else "<%s>" % tag
    return (tag, "%s\n%s\n</%s>" % (open_tag, "\n".join(parts), tag)), i


def _table(lines: list, i: int, opts: Options):
    header = _split_row(lines[i])
    aligns = []
    for cell in _split_row(lines[i + 1]):
        cell = cell.strip()
        aligns.append("right" if cell.endswith(":") and not cell.startswith(":") else
                      "center" if cell.endswith(":") and cell.startswith(":") else "")
    i += 2
    rows = []
    while i < len(lines) and lines[i].strip() and "|" in lines[i]:
        rows.append(_split_row(lines[i]))
        i += 1

    def cells(row, tag):
        out = []
        for n, cell in enumerate(row):
            align = aligns[n] if n < len(aligns) else ""
            style = ' class="%s"' % align if align else ""
            scope = ' scope="col"' if tag == "th" else ""
            out.append("<%s%s%s>%s</%s>" % (tag, scope, style, inline(cell, opts), tag))
        return "".join(out)

    body = "\n".join("<tr>%s</tr>" % cells(r, "td") for r in rows)
    head = cells(header, "th")
    # The wrapper scrolls sideways on a narrow screen and takes keyboard focus, so it needs a role and a name.
    names = [html.unescape(re.sub(r"<[^>]+>", "", cell)).strip() for cell in re.findall(r"<th[^>]*>(.*?)</th>", head)]
    # Column names are joined with semicolons: a name may hold a comma of its own.
    label = "Table: " + "; ".join(name for name in names if name) if any(names) else "Table"
    html_out = ('<div class="table-wrap" role="group" aria-label="%s" tabindex="0"><table>\n<thead><tr>%s</tr></thead>\n'
                "<tbody>\n%s\n</tbody>\n</table></div>" % (attr(label), head, body))
    return ("table", html_out), i


def _blocks(lines: list, opts: Options) -> list:
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        fence = FENCE_RE.match(line)
        if fence:
            indent, marker, lang = len(fence.group(1)), fence.group(2), fence.group(3)
            code = []
            i += 1
            while i < len(lines):
                closing = re.match(r"^\s{0,3}(`{3,}|~{3,})\s*$", lines[i])
                if closing and closing.group(1)[0] == marker[0] and len(closing.group(1)) >= len(marker):
                    i += 1
                    break
                code.append(lines[i][min(_indent(lines[i]), indent):])
                i += 1
            else:
                raise ValueError("code block is not closed: %r" % line)
            cls = ' class="language-%s"' % attr(lang) if lang else ""
            label = ' data-lang="%s"' % attr(lang) if lang else ""
            out.append(("pre", "<pre%s tabindex=\"0\"><code%s>%s</code></pre>" % (label, cls, esc("\n".join(code)))))
            continue
        directive = DIRECTIVE_RE.match(line)
        if directive and opts.directive:
            out.append(("raw", opts.directive(directive.group(1), directive.group(2).strip())))
            i += 1
            continue
        heading = HEADING_RE.match(line)
        if heading:
            level = min(6, len(heading.group(1)) + opts.heading_offset)
            inner = inline(heading.group(2), opts)
            ident = opts.unique_id(slugify(inner))
            opts.headings.append((level, ident, inner))
            id_attr = ' id="%s"' % ident if opts.heading_ids else ""
            out.append(("h", "<h%d%s>%s</h%d>" % (level, id_attr, inner, level)))
            i += 1
            continue
        if RULE_RE.match(line):
            out.append(("hr", "<hr>"))
            i += 1
            continue
        if "|" in line and i + 1 < len(lines) and TABLE_SEP_RE.match(lines[i + 1]):
            block, i = _table(lines, i, opts)
            out.append(block)
            continue
        if line.lstrip().startswith(">"):
            quote = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(("quote", "<blockquote>\n%s\n</blockquote>" % "\n".join(b[1] for b in _blocks(quote, opts))))
            continue
        if LIST_RE.match(line):
            block, i = _list(lines, i, opts)
            out.append(block)
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not _starts_block(lines[i]) and not (
                "|" in lines[i] and i + 1 < len(lines) and TABLE_SEP_RE.match(lines[i + 1])):
            para.append(lines[i].strip())
            i += 1
        out.append(("p", "<p>%s</p>" % inline(" ".join(para), opts)))
    return out


def render(text: str, opts: Options | None = None) -> str:
    opts = opts or Options()
    lines = text.replace("\r\n", "\n").replace("\t", "    ").split("\n")
    return "\n".join(block[1] for block in _blocks(lines, opts))


def split_front_matter(text: str):
    """Returns (dict of the leading `key: value` block between --- lines, body)."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("front matter is not closed")
    meta = {}
    for line in text[4:end].split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError("front matter line without a colon: %r" % line)
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    return meta, text[end + 5:]


def sections(body: str, level: int = 2):
    """Split a body at its headings of one level (`## ` by default). Returns (intro, [(title, text), ...]).

    Lines inside fenced code blocks are never taken for headings.
    """
    marker = "#" * level + " "
    intro, parts, current, in_fence = [], [], None, None
    for line in body.replace("\r\n", "\n").split("\n"):
        fence = FENCE_RE.match(line)
        if fence:
            if in_fence is None:
                in_fence = fence.group(2)[0]
            elif fence.group(2)[0] == in_fence and not fence.group(3):
                in_fence = None
        if in_fence is None and line.startswith(marker):
            current = [line[len(marker):].strip(), []]
            parts.append(current)
            continue
        (current[1] if current else intro).append(line)
    return "\n".join(intro).strip(), [(t, "\n".join(b).strip()) for t, b in parts]
