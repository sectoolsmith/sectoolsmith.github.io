"""Tests for tools/md.py, the Markdown subset this site is written in.

    python3 -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

import md  # noqa: E402


class Inline(unittest.TestCase):
    def test_text_is_escaped(self):
        self.assertEqual(md.inline('a < b & "c" > d'), 'a &lt; b &amp; "c" &gt; d')

    def test_raw_html_is_not_passed_through(self):
        self.assertEqual(md.inline("<script>alert(1)</script>"), "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_code_span(self):
        self.assertEqual(md.inline("use `a < b` here"), "use <code>a &lt; b</code> here")

    def test_code_span_keeps_markup_characters(self):
        self.assertEqual(md.inline("`**not bold** [x](y)`"), "<code>**not bold** [x](y)</code>")

    def test_double_backtick_code_span_holds_a_backtick(self):
        self.assertEqual(md.inline("``a ` b``"), "<code>a ` b</code>")

    def test_code_span_with_pipes_and_quotes(self):
        self.assertEqual(md.inline("`process.env.X || '...'`"), "<code>process.env.X || '...'</code>")

    def test_unclosed_backtick_is_text(self):
        self.assertEqual(md.inline("a ` b"), "a ` b")

    def test_bold_and_italics(self):
        self.assertEqual(md.inline("**bold** and *it*"), "<strong>bold</strong> and <em>it</em>")

    def test_bold_holding_code(self):
        self.assertEqual(md.inline("**`KDF`**: x"), "<strong><code>KDF</code></strong>: x")

    def test_italics_holding_a_question(self):
        self.assertEqual(md.inline("1. *Is it constant time?* If not"), "1. <em>Is it constant time?</em> If not")

    def test_star_in_ordinary_text_is_kept(self):
        self.assertEqual(md.inline("2 * 3 * 4"), "2 * 3 * 4")
        self.assertEqual(md.inline("glob **/*.md here"), "glob **/*.md here")

    def test_snake_case_is_not_italics(self):
        self.assertEqual(md.inline("key_size and verify_signature"), "key_size and verify_signature")

    def test_link(self):
        self.assertEqual(md.inline("[text](https://a.example/b?c=1&d=2)"),
                         '<a href="https://a.example/b?c=1&amp;d=2">text</a>')

    def test_link_with_brackets_in_url(self):
        self.assertEqual(md.inline("[w](https://a.example/x_(y))"), '<a href="https://a.example/x_(y)">w</a>')

    def test_link_text_with_code(self):
        self.assertEqual(md.inline("[`--mask`](/usage/)"), '<a href="/usage/"><code>--mask</code></a>')

    def test_brackets_without_target_are_text(self):
        self.assertEqual(md.inline("algorithms: [...] and a[0]"), "algorithms: [...] and a[0]")

    def test_autolink(self):
        self.assertEqual(md.inline("<https://a.example/>"), '<a href="https://a.example/">https://a.example/</a>')

    def test_escapes(self):
        self.assertEqual(md.inline(r"\*not italics\* and \`no code\`"), "*not italics* and `no code`")

    def test_link_hook(self):
        opts = md.Options(link=lambda url: "/base" + url if url.startswith("/") else url)
        self.assertEqual(md.inline("[a](/x/)", opts), '<a href="/base/x/">a</a>')

    def test_code_hook_and_no_nested_links(self):
        opts = md.Options(code=lambda text: '<a href="/r/"><code>%s</code></a>' % text if text == "RULE" else None)
        self.assertEqual(md.inline("`RULE` and `other`", opts), '<a href="/r/"><code>RULE</code></a> and <code>other</code>')
        self.assertEqual(md.inline("[see `RULE`](/x/)", opts), '<a href="/x/">see <code>RULE</code></a>')

    def test_plain(self):
        self.assertEqual(md.plain("**`A`** < [b](https://b.example/)"), "A < b")


class Blocks(unittest.TestCase):
    def test_paragraphs(self):
        self.assertEqual(md.render("one\ntwo\n\nthree"), "<p>one two</p>\n<p>three</p>")

    def test_headings_get_ids(self):
        opts = md.Options()
        html = md.render("## What to do instead\n\n## What to do instead", opts)
        self.assertEqual(html, '<h2 id="what-to-do-instead">What to do instead</h2>\n'
                               '<h2 id="what-to-do-instead-2">What to do instead</h2>')
        self.assertEqual([h[1] for h in opts.headings], ["what-to-do-instead", "what-to-do-instead-2"])

    def test_heading_offset(self):
        self.assertEqual(md.render("### Hashing", md.Options(heading_offset=-1)), '<h2 id="hashing">Hashing</h2>')

    def test_heading_with_code(self):
        self.assertEqual(md.render("## The `--mask` option"), '<h2 id="the-mask-option">The <code>--mask</code> option</h2>')

    def test_bullets(self):
        self.assertEqual(md.render("- a\n- b"), "<ul>\n<li>a</li>\n<li>b</li>\n</ul>")

    def test_numbered(self):
        self.assertEqual(md.render("1. a\n2. b"), "<ol>\n<li>a</li>\n<li>b</li>\n</ol>")

    def test_numbered_start(self):
        self.assertTrue(md.render("3. a\n4. b").startswith('<ol start="3">'))

    def test_nested_bullets(self):
        html = md.render("- a\n  - a1\n  - a2\n- b")
        self.assertEqual(html, "<ul>\n<li>a\n<ul>\n<li>a1</li>\n<li>a2</li>\n</ul></li>\n<li>b</li>\n</ul>")

    def test_numbered_inside_bullets_and_back(self):
        src = "- **X**: two questions:\n  1. *One?* yes\n  2. *Two?* no\n  - In PHP, also this\n- **Y**: z"
        html = md.render(src)
        self.assertIn("<ol>\n<li><em>One?</em> yes</li>\n<li><em>Two?</em> no</li>\n</ol>", html)
        self.assertIn("<ul>\n<li>In PHP, also this</li>\n</ul></li>", html)
        self.assertTrue(html.endswith("<li><strong>Y</strong>: z</li>\n</ul>"))

    def test_list_nested_under_a_three_space_numbered_item(self):
        src = "4. Rule groups\n   - [Hashing](#hashing): `A`\n   - [JWT](#jwt): `B`\n5. Next"
        html = md.render(src)
        self.assertIn('<ol start="4">', html)
        self.assertIn('<li><a href="#hashing">Hashing</a>: <code>A</code></li>', html)
        self.assertIn("<li>Next</li>", html)

    def test_code_block_in_list_item(self):
        src = "- Find it:\n  ```bash\n  git log | head\n  ```\n  then go on\n- next"
        html = md.render(src)
        self.assertIn('<pre data-lang="bash" tabindex="0"><code class="language-bash">git log | head</code></pre>', html)
        self.assertIn("<p>then go on</p>", html)

    def test_loose_list(self):
        self.assertEqual(md.render("- a\n\n- b"), "<ul>\n<li><p>a</p></li>\n<li><p>b</p></li>\n</ul>")

    def test_list_then_paragraph(self):
        self.assertEqual(md.render("- a\n\nafter"), "<ul>\n<li>a</li>\n</ul>\n<p>after</p>")

    def test_fenced_code_is_escaped_and_kept_verbatim(self):
        html = md.render("```js\nif (a < b && c) { **x** }\n\n  indented `tick`\n```")
        self.assertEqual(html, '<pre data-lang="js" tabindex="0"><code class="language-js">if (a &lt; b &amp;&amp; c) { **x** }\n\n'
                               '  indented `tick`</code></pre>')

    def test_fence_without_language(self):
        self.assertEqual(md.render("```\nplain\n```"), '<pre tabindex="0"><code>plain</code></pre>')

    def test_unclosed_fence_is_an_error(self):
        with self.assertRaises(ValueError):
            md.render("```js\nno end")

    def test_heading_marker_inside_code_is_not_a_heading(self):
        html = md.render("```bash\n# a comment\n## another\n```")
        self.assertNotIn("<h", html)

    def test_table(self):
        src = "| Kind | Meaning |\n|---|---|\n| `weak` | a \\| b |\n| `good` | fine |"
        html = md.render(src)
        self.assertIn('<th scope="col">Kind</th><th scope="col">Meaning</th>', html)
        self.assertIn("<td><code>weak</code></td><td>a | b</td>", html)
        self.assertTrue(html.startswith(
            '<div class="table-wrap" role="group" aria-label="Table: Kind; Meaning" tabindex="0"><table>'))

    def test_table_label_is_plain_text(self):
        html = md.render("| `--out` FILE | What it *does* & more |\n|---|---|\n| a | b |")
        self.assertIn('aria-label="Table: --out FILE; What it does &amp; more"', html)

    def test_table_label_keeps_a_comma_inside_a_column_name(self):
        html = md.render("| Who | What, and by when |\n|---|---|\n| a | b |")
        self.assertIn('aria-label="Table: Who; What, and by when"', html)

    def test_table_code_cell_with_escaped_pipes(self):
        src = "| Rule | Means |\n|---|---|\n| `X` | `a \\|\\| 'b'` here |"
        self.assertIn("<td><code>a || 'b'</code> here</td>", md.render(src))

    def test_table_alignment_uses_classes_not_styles(self):
        html = md.render("| a | b |\n|---|---:|\n| 1 | 2 |")
        self.assertIn('<td class="right">2</td>', html)
        self.assertNotIn("style=", html)

    def test_table_right_after_a_paragraph(self):
        html = md.render("Intro line.\n| a | b |\n|---|---|\n| 1 | 2 |")
        self.assertTrue(html.startswith("<p>Intro line.</p>\n<div"))

    def test_rule(self):
        self.assertEqual(md.render("a\n\n---\n\nb"), "<p>a</p>\n<hr>\n<p>b</p>")

    def test_blockquote(self):
        self.assertEqual(md.render("> quoted **text**"), "<blockquote>\n<p>quoted <strong>text</strong></p>\n</blockquote>")

    def test_directive(self):
        opts = md.Options(directive=lambda name, args: "<x-%s>%s</x-%s>" % (name, args, name))
        self.assertEqual(md.render("{{demo-figure}}\n\n{{note with words}}", opts),
                         "<x-demo-figure></x-demo-figure>\n<x-note>with words</x-note>")

    def test_directive_like_line_in_code_is_kept(self):
        opts = md.Options(directive=lambda name, args: "X")
        self.assertIn("{{demo}}", md.render("```text\n{{demo}}\n```", opts))


class FrontMatter(unittest.TestCase):
    def test_split(self):
        meta, body = md.split_front_matter("---\ntitle: A: b\nrelated: X, Y\n---\nBody\n")
        self.assertEqual(meta, {"title": "A: b", "related": "X, Y"})
        self.assertEqual(body, "Body\n")

    def test_none(self):
        self.assertEqual(md.split_front_matter("Body"), ({}, "Body"))

    def test_unclosed(self):
        with self.assertRaises(ValueError):
            md.split_front_matter("---\ntitle: a\n")


class Sections(unittest.TestCase):
    def test_split_ignores_headings_in_code(self):
        intro, parts = md.sections("Intro.\n\n## One\n\ntext\n\n```bash\n## not a heading\n```\n\n## Two\n\nmore")
        self.assertEqual(intro, "Intro.")
        self.assertEqual([t for t, _ in parts], ["One", "Two"])
        self.assertIn("## not a heading", parts[0][1])


if __name__ == "__main__":
    unittest.main()
