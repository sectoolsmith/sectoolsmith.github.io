"""Tests for the checks tools/build.py makes on its sources, and for what the build would write.

The tests read the site's sources and must never change or delete a file of the site. tools/build.py is
imported under a guard, and every test of this file runs under one (class Guard). In the site folder the guard
stops and records a file opened for writing with open, io.open or os.open, and the calls of os and shutil that
its lists name, which make, copy, move or delete; the import or the test fails if one was made that it did not
ask for.

The guard sees nothing else. Among what it cannot see: a subprocess; a call that works on a file descriptor; a
file opened with io.FileIO; an entry made with os.mkfifo or os.mknod; a module that took its own reference to
one of the guarded calls before the guard started, other than pathlib on Python 3.9 and 3.10, whose references
are replaced as well; a change of a file's times or permissions; and Python's own __pycache__ folders, which
are still written.

    python3 -m unittest discover -s tests
"""
import builtins
import contextlib
import errno
import io
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.realpath(os.path.dirname(HERE))
DATE = "2026-01-01"


def inside(path):
    """True for a path in the site folder, the folder itself included.

    A path is in the site when its folder is, whatever its last name points to, and also when it leads into the
    site through a link. So a link in the site that points out of it counts, and so does a link outside it that
    points in. A file descriptor is never in the site."""
    if isinstance(path, int):
        return False
    try:
        full = os.path.abspath(os.fsdecode(os.fspath(path)))
    except (TypeError, ValueError):
        return False
    folder, name = os.path.split(full)
    try:
        folder = os.path.realpath(folder)
    except (OSError, ValueError):
        pass
    forms = [os.path.join(folder, name) if name else folder]       # where the name itself is
    try:
        forms.append(os.path.realpath(full))                         # where it leads, if it is a link
    except (OSError, ValueError):
        pass
    return any(form == SITE or form.startswith(SITE + os.sep) for form in forms)


class Guard:
    """Stops, in the site folder only, what would write or delete there, and records each attempt.

    made holds (name, path) for each attempt. A file whose name is in unreadable cannot be opened at all. The
    call named by failing raises the error of a folder that may not be written to."""

    ONE_PATH = ((os, ("makedirs", "mkdir", "remove", "unlink", "rmdir", "removedirs", "truncate")),
                (shutil, ("rmtree",)))
    COPIES = ((os, ("symlink", "link")), (shutil, ("copyfile", "copy", "copy2", "copytree")))   # write the second
    MOVES = ((os, ("rename", "renames", "replace")), (shutil, ("move",)))                       # change both
    WRITING = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def __init__(self):
        self.made = []
        self.unreadable = ()
        self.failing = None
        self.stack = contextlib.ExitStack()

    def take(self):
        """The attempts so far, which the test then answers for."""
        made, self.made = self.made, []
        return made

    def note(self, name, path):
        self.made.append((name, os.fspath(path)))
        if self.failing == name:
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(path))

    def start(self):
        real_open, real_os_open = builtins.open, os.open
        stand_ins = {}      # the call that was there -> what stands in for it

        def guarded_open(file, mode="r", *args, **kwargs):
            if not isinstance(file, int) and os.path.basename(os.fspath(file)) in self.unreadable:
                raise PermissionError(errno.EACCES, "Permission denied", os.fspath(file))
            if set(mode) & set("wax+") and inside(file):
                self.note("open", file)
                return io.BytesIO() if "b" in mode else io.StringIO()
            return real_open(file, mode, *args, **kwargs)

        def guarded_os_open(path, flags, *args, **kwargs):
            if flags & self.WRITING and kwargs.get("dir_fd") is None and inside(path):
                self.note("os.open", path)
                raise PermissionError(errno.EACCES, "Permission denied", os.fspath(path))
            return real_os_open(path, flags, *args, **kwargs)

        def one_path(name, real):
            def call(path, *args, **kwargs):
                if kwargs.get("dir_fd") is None and inside(path):
                    return self.note(name, path)
                return real(path, *args, **kwargs)
            return call

        def copy(name, real):
            def call(src, dst, *args, **kwargs):
                if kwargs.get("dir_fd") is None and kwargs.get("dst_dir_fd") is None and inside(dst):
                    return self.note(name, dst)
                return real(src, dst, *args, **kwargs)
            return call

        def move(name, real):
            def call(src, dst, *args, **kwargs):
                if kwargs.get("src_dir_fd") is None and kwargs.get("dst_dir_fd") is None:
                    for path in (dst, src):
                        if inside(path):
                            return self.note(name, path)
                return real(src, dst, *args, **kwargs)
            return call

        def replace(owner, name, stand_in):
            stand_ins[getattr(owner, name)] = stand_in
            self.stack.enter_context(mock.patch.object(owner, name, stand_in))

        replace(builtins, "open", guarded_open)
        replace(io, "open", guarded_open)
        replace(os, "open", guarded_os_open)
        for wrap, groups in ((one_path, self.ONE_PATH), (copy, self.COPIES), (move, self.MOVES)):
            for module, names in groups:
                for name in names:
                    replace(module, name, wrap(name, getattr(module, name)))
        # pathlib on Python 3.9 and 3.10 took its own references to some of these calls when it was imported.
        accessor = getattr(pathlib, "_NormalAccessor", None)
        for name, kept in (list(vars(accessor).items()) if accessor else []):
            kept = kept.__func__ if isinstance(kept, staticmethod) else kept
            stand_in = stand_ins.get(kept) if callable(kept) else None
            if stand_in is not None:
                self.stack.enter_context(mock.patch.object(accessor, name, staticmethod(stand_in)))

    def stop(self):
        self.stack.close()

    def probe(self):
        """Try the calls the build's writing step uses on paths of the site that cannot be written, and give the
        names of those the guard did not stop. With a guard that has stopped working the real calls fail there
        and change nothing, so the fault shows before a test lets the writing step run."""
        gone = os.path.join(SITE, "docs", "never-there")
        tries = (("rmtree", lambda: shutil.rmtree(gone)),
                 ("makedirs", lambda: os.makedirs(os.path.join(SITE, "src", "site.json", "never-there"))),
                 ("open", lambda: open(os.path.join(gone, "a.txt"), "w").close()))
        kept, missed = self.made, []
        for name, call in tries:
            self.made = []
            try:
                call()
            except OSError:
                pass
            if [made[0] for made in self.made] != [name]:
                missed.append(name)
        self.made = kept
        return missed


sys.path.insert(0, os.path.join(HERE, "..", "tools"))

if "build" in sys.modules:
    raise RuntimeError("a module named build was imported before this one, so nothing guarded its import: take "
                       "build from this module (from test_build import build) and do not import it on its own")
_at_import = Guard()
_at_import.start()
try:
    import build  # noqa: E402
finally:
    _at_import.stop()
if _at_import.made:
    raise RuntimeError("tools/build.py wrote or deleted in the site folder, or would have, while it was imported: %r"
                       % _at_import.made)
if os.path.realpath(getattr(build, "ROOT", os.sep)) != SITE:
    raise RuntimeError("the module build that was imported is not this site's tools/build.py")


class SiteTest(unittest.TestCase):
    """A test under the guard. It fails if the guard stopped something in the site folder that the test did not
    take on itself with self.guard.take()."""

    def setUp(self):
        self.guard = Guard()
        self.addCleanup(self.end_guard)
        self.guard.start()

    def end_guard(self):
        self.guard.stop()
        self.assertEqual(self.guard.made, [], "the guard stopped a write or a deletion in the site folder")

    def run_build(self, date=DATE, stub=True, breaking=None):
        """Run the whole build from its entry point.

        With stub, the writing step is replaced, so that the test sees the plan and not its execution; breaking
        is an error for the replaced step to raise. Without stub the real step runs under the guard, once the
        guard has shown that it stops the calls of that step. Returns the exit code, what the build printed, its
        error output, the plans handed to the writing step, and what the guard recorded, which the caller then
        answers for."""
        if not stub:
            self.assertEqual(self.guard.probe(), [], "the guard does not stop these calls: the writing step was not run")
        plans = []
        real = build.Site.write_out

        def write_out(site, plan):
            plans.append(plan)
            if breaking is not None:
                raise breaking
            if not stub:
                real(site, plan)

        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(sys, "argv", ["build.py", "--date", date]))
            stack.enter_context(mock.patch.object(build.Site, "write_out", write_out))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(err))
            try:
                code = build.main()
            except SystemExit as stop:      # the command line was refused
                code = stop.code
        return code, out.getvalue(), err.getvalue(), plans, self.guard.take()

    def stopped(self, message):
        """The build ends with that one line on its error output, and writes and deletes nothing."""
        code, out, err, plans, made = self.run_build()
        self.assertEqual(code, 1)
        self.assertRegex(err.strip(), message)
        self.assertEqual(err.strip().count("\n"), 0, err)
        self.assertEqual((out, plans, made), ("", [], []))


@contextlib.contextmanager
def site_json(**changes):
    """Let build.py read src/site.json with some keys replaced, for the length of a with block."""
    real = build.read_json

    def changed(path):
        data = real(path)
        if os.path.basename(path) == "site.json":
            data = dict(data, **changes)
        return data

    with mock.patch.object(build, "read_json", changed):
        yield


@contextlib.contextmanager
def json_file(name, text):
    """Let build.py read the JSON file of that name from a stand-in with this text, for the length of a with block."""
    real = build.read_json
    with tempfile.TemporaryDirectory() as folder:
        stand_in = os.path.join(folder, name)
        with open(stand_in, "w", encoding="utf-8") as handle:
            handle.write(text)
        with mock.patch.object(build, "read_json",
                               lambda path: real(stand_in if os.path.basename(path) == name else path)):
            yield


@contextlib.contextmanager
def extra_root_file(name):
    """Let build.py find one more file, of that name, under src/root, for the length of a with block."""
    root = os.path.join(build.SRC, "root")
    listdir, read_bytes = os.listdir, build.read_bytes
    with mock.patch.object(os, "listdir", lambda path: listdir(path) + ([name] if path == root else [])), \
            mock.patch.object(build, "read_bytes",
                              lambda path: b"" if path == os.path.join(root, name) else read_bytes(path)):
        yield


class TheGuard(SiteTest):
    """The guard itself. Its targets are paths of the site that do not exist, in a folder that does not exist, so
    that a guard which has stopped working makes these tests fail and leaves the site as it is."""

    GONE = os.path.join(build.OUT, "never-there")

    def test_it_stops_and_records_writes_and_deletions_in_the_site_folder(self):
        new, other = os.path.join(self.GONE, "a.txt"), os.path.join(self.GONE, "b.txt")
        sub, tree = os.path.join(self.GONE, "sub"), os.path.join(self.GONE, "tree")
        real = os.path.join(build.SRC, "site.json")
        away = os.path.join(tempfile.gettempdir(), "never-made.txt")
        with open(new, "w", encoding="utf-8") as handle:
            handle.write("x")
        with open(new, "ab") as handle:
            handle.write(b"x")
        with self.assertRaises(PermissionError):
            os.open(new, os.O_WRONLY | os.O_CREAT)
        os.remove(new)
        os.unlink(new)
        os.rename(new, other)
        os.replace(new, other)
        os.renames(new, away)
        os.mkdir(sub)
        os.makedirs(os.path.join(real, "sub"), exist_ok=True)       # below a file: the real call fails as well
        os.rmdir(sub)
        os.removedirs(sub)
        os.truncate(new, 0)
        os.symlink(real, new)
        os.link(real, new)
        shutil.rmtree(self.GONE)
        shutil.copyfile(real, new)
        shutil.copy(real, new)
        shutil.copy2(real, new)
        shutil.copytree(sub, tree)                                  # from a folder that is not there
        shutil.move(new, away)
        made = self.guard.take()
        self.assertEqual(made, [("open", new), ("open", new), ("os.open", new), ("remove", new), ("unlink", new),
                                ("rename", other), ("replace", other), ("renames", new), ("mkdir", sub),
                                ("makedirs", os.path.join(real, "sub")), ("rmdir", sub), ("removedirs", sub),
                                ("truncate", new), ("symlink", new), ("link", new), ("rmtree", self.GONE),
                                ("copyfile", new), ("copy", new), ("copy2", new), ("copytree", tree), ("move", new)])
        replaced = {name for group in (Guard.ONE_PATH, Guard.COPIES, Guard.MOVES) for _, names in group
                    for name in names}
        self.assertEqual(replaced, {name for name, _ in made} - {"open", "os.open"},
                         "every call the guard replaces is tried in this test")
        self.assertFalse(os.path.lexists(self.GONE))
        self.assertFalse(os.path.lexists(away))
        self.assertTrue(os.path.isfile(real))

    def test_it_stops_the_same_calls_made_through_pathlib(self):
        new, other = pathlib.Path(self.GONE, "a.txt"), pathlib.Path(self.GONE, "b.txt")
        sub = pathlib.Path(self.GONE, "sub")
        new.write_text("x", encoding="utf-8")
        with new.open("wb") as handle:
            handle.write(b"x")
        with self.assertRaises(PermissionError):
            new.touch()
        new.unlink()
        new.rename(other)
        new.replace(other)
        sub.mkdir()
        sub.rmdir()
        self.assertEqual(self.guard.take(),
                         [("open", str(new)), ("open", str(new)), ("os.open", str(new)), ("unlink", str(new)),
                          ("rename", str(other)), ("replace", str(other)), ("mkdir", str(sub)), ("rmdir", str(sub))])
        self.assertFalse(os.path.lexists(self.GONE))

    def test_it_leaves_other_folders_and_reading_alone(self):
        with open(os.path.join(build.SRC, "site.json"), encoding="utf-8") as handle:
            self.assertTrue(handle.read())
        with tempfile.TemporaryDirectory() as folder:
            name = os.path.join(folder, "a", "b.txt")
            os.makedirs(os.path.dirname(name))
            with open(name, "w", encoding="utf-8") as handle:
                handle.write("x")
            shutil.copyfile(name, name + ".copy")
            os.replace(name + ".copy", name + ".moved")
            os.remove(name)
            shutil.copyfile(os.path.join(build.SRC, "site.json"), os.path.join(folder, "a", "site.json"))
            pathlib.Path(folder, "a", "c.txt").write_text("x", encoding="utf-8")
            pathlib.Path(folder, "a", "c.txt").unlink()
            self.assertEqual(sorted(os.listdir(os.path.dirname(name))), ["b.txt.moved", "site.json"])
        self.assertFalse(os.path.exists(folder))

    def test_a_link_counts_as_in_the_site_when_it_is_there_or_points_there(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = os.path.realpath(folder)
            site, outside = os.path.join(folder, "site"), os.path.join(folder, "outside.txt")
            kept, way_in = os.path.join(site, "kept.txt"), os.path.join(folder, "way-in")
            os.mkdir(site)
            for name in (outside, kept):
                with open(name, "w", encoding="utf-8") as handle:
                    handle.write("x")
            os.symlink(outside, os.path.join(site, "link"))
            os.symlink(kept, way_in)
            with mock.patch.object(sys.modules[__name__], "SITE", site):
                self.assertTrue(inside(os.path.join(site, "link")))
                self.assertTrue(inside(way_in))
                self.assertTrue(inside(site))
                self.assertTrue(inside(os.path.join(site, "no", "such", "file")))
                self.assertFalse(inside(outside))
                self.assertFalse(inside(site + "-old"))
                self.assertFalse(inside(3))
                with open(way_in, "w", encoding="utf-8") as handle:
                    handle.write("changed")
                self.assertEqual(self.guard.take(), [("open", way_in)])
            with open(kept, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "x")

    def test_a_test_that_leaves_an_attempt_unanswered_fails(self):
        gone = os.path.join(self.GONE, "a.txt")

        class Careless(SiteTest):
            def runTest(self):
                os.remove(gone)

        result = unittest.TestResult()
        Careless().run(result)
        self.assertEqual((len(result.failures), len(result.errors)), (1, 0))
        self.assertIn("the guard stopped a write or a deletion in the site folder", result.failures[0][1])

    def test_a_guard_with_a_hole_is_noticed_before_the_writing_step_runs(self):
        self.assertEqual(self.guard.probe(), [])
        with mock.patch.object(shutil, "rmtree", lambda path, *args, **kwargs: None):     # a call nobody stops
            self.assertEqual(self.guard.probe(), ["rmtree"])
            with self.assertRaisesRegex(AssertionError, "the writing step was not run"):
                self.run_build(stub=False)
        self.assertEqual(self.guard.take(), [])


class SeeAlso(SiteTest):
    def test_the_configuration_in_the_repository_loads(self):
        site = build.Site(DATE)
        site.load_triage()
        self.assertTrue(site.chapters)
        self.assertEqual(set(site.rule_chapter), set(site.rules))

    def refused(self, value, message="see_also of chapter"):
        site = build.Site(DATE)
        site.cfg["chapters"][0]["see_also"] = value
        with self.assertRaisesRegex(build.BuildError, message):
            site.load_triage()

    def test_an_entry_takes_label_link_and_note(self):
        self.refused([["a label without a note", "/weak-crypto-scan/"]])

    def test_it_is_a_list_of_lists(self):
        self.refused("/weak-crypto-scan/")
        self.refused(["label", "/weak-crypto-scan/", "note"])
        self.refused(None)

    def test_no_part_is_blank_or_something_other_than_text(self):
        self.refused([["label", "/weak-crypto-scan/", " "]])
        self.refused([["label", "/weak-crypto-scan/", ""]])
        self.refused([["label", 7, "note"]])

    def test_a_chapter_without_a_page_of_its_own_cannot_have_one(self):
        site = build.Site(DATE)
        chapter = next(c for c in site.cfg["chapters"] if c.get("inline"))
        chapter["see_also"] = [["label", "/weak-crypto-scan/", "note"]]
        with self.assertRaisesRegex(build.BuildError, "cannot have see_also"):
            site.load_triage()


class NoInsteadLink(SiteTest):
    def test_it_names_rules_that_exist(self):
        with site_json(no_instead_link=["NO_SUCH_RULE"]):
            with self.assertRaisesRegex(build.BuildError, "rules that do not exist"):
                build.Site(DATE)

    def test_it_is_a_list_of_names(self):
        for wrong in ("SSH_ALGO", None, [7], {"SSH_ALGO": True}):
            with self.subTest(value=wrong), site_json(no_instead_link=wrong):
                with self.assertRaisesRegex(build.BuildError, "must be a list of rule names"):
                    build.Site(DATE)


class WholeBuild(SiteTest):
    """The build from its entry point. A build that fails on its sources must not write or delete anything."""

    def test_the_plan_writes_only_where_the_build_may_write(self):
        code, out, err, plans, made = self.run_build()
        self.assertEqual((code, err, len(plans), made), (0, "", 1, []))
        targets = [target for target, _ in plans[0]]
        self.assertEqual(len(targets), len(set(targets)))
        for target, data in plans[0]:
            self.assertTrue(target == build.LASTMOD or target.startswith((build.OUT + os.sep, build.WORK + os.sep)),
                            target)
            self.assertNotIn("..", target.split(os.sep), target)
            self.assertIsInstance(data, (str, bytes), target)
        for name in ("index.html", "404.html", "sitemap.xml", "robots.txt", "llms.txt", ".nojekyll"):
            self.assertIn(os.path.join(build.OUT, name), targets)
        self.assertIn(build.LASTMOD, targets)

    def test_the_writing_step_writes_each_file_of_the_plan_once_and_clears_only_docs(self):
        code, out, err, plans, made = self.run_build(stub=False)
        self.assertEqual((code, err, len(plans)), (0, "", 1))
        self.assertEqual(sorted(path for name, path in made if name == "open"),
                         sorted(target for target, _ in plans[0]))
        others = [call for call in made if call[0] not in ("open", "makedirs")]
        self.assertEqual(others, [("rmtree", build.OUT)] if os.path.isdir(build.OUT) else [])
        if others:
            self.assertEqual(made[0], others[0], "docs/ is cleared before anything is written, not after")

    def test_a_wrong_rule_name_stops_the_build_with_one_line(self):
        with site_json(no_instead_link=["NO_SUCH_RULE"]):
            self.stopped(r"^build failed: site\.json: no_instead_link names rules that do not exist: "
                         r"\['NO_SUCH_RULE'\]$")

    def test_a_date_file_that_does_not_parse_stops_the_build(self):
        with json_file("lastmod.json", '{"/": }'):
            self.stopped(r"^build failed: .*lastmod\.json is not valid JSON: Expecting value")

    def test_a_date_file_of_another_form_stops_the_build(self):
        for wrong in ('[]', '{"/": "2026-01-01"}', '{"/": {"hash": "0"}}', '{"/": {"hash": "0", "date": "today"}}',
                      '{"/": {"hash": 0, "date": "2026-01-01"}}', '{"/": {"hash": "0", "date": "2026-02-30"}}'):
            with self.subTest(text=wrong), json_file("lastmod.json", wrong):
                self.stopped(r"^build failed: src/lastmod\.json is not in the form the build writes: ")

    def test_a_file_carried_as_it_is_that_cannot_be_read_stops_the_build(self):
        self.guard.unreadable = ("demo.svg",)
        self.stopped(r"^build failed: src[/\\]upstream[/\\]weak-crypto-scan[/\\]demo\.svg: Permission denied$")

    def test_a_stylesheet_that_cannot_be_read_stops_the_build(self):
        self.guard.unreadable = ("site.css",)
        self.stopped(r"^build failed: src[/\\]static[/\\]site\.css: Permission denied$")

    def test_a_file_with_the_name_of_a_folder_of_the_site_stops_the_build(self):
        with extra_root_file("assets"):
            self.stopped(r"^build failed: docs[/\\]assets would be a file and a folder at once: ")

    def test_a_file_with_the_name_of_a_page_stops_the_build(self):
        with extra_root_file("index.html"):
            self.stopped(r"^build failed: docs[/\\]index\.html would be written twice: ")

    def test_a_file_named_like_another_but_for_its_case_stops_the_build(self):
        with extra_root_file("Robots.txt"):
            self.stopped(r"^build failed: docs[/\\]Robots\.txt and docs[/\\]robots\.txt are one file on some "
                         r"systems: they differ only in case or in the Unicode form of a letter$")

    def test_a_folder_named_like_another_but_for_its_case_stops_the_build(self):
        with extra_root_file(os.path.join("Assets", "x.txt")):
            self.stopped(r"^build failed: docs[/\\]assets and docs[/\\]Assets are one folder on some systems: "
                         r"they differ only in case or in the Unicode form of a letter$")

    def test_docs_that_is_a_link_or_a_file_is_refused(self):
        islink, isdir, lexists = os.path.islink, os.path.isdir, os.path.lexists
        with mock.patch.object(os.path, "islink", lambda path: path == build.OUT or islink(path)):
            self.stopped(r"^build failed: docs is a symbolic link, not a folder: refusing to clear it$")
        with mock.patch.object(os.path, "isdir", lambda path: path != build.OUT and isdir(path)), \
                mock.patch.object(os.path, "lexists", lambda path: path == build.OUT or lexists(path)):
            self.stopped(r"^build failed: docs is a file, not a folder: refusing to clear it$")

    def test_a_date_that_does_not_exist_is_refused_on_the_command_line(self):
        for wrong in ("2026-02-30", "2026-13-01", "11 December 2026"):
            with self.subTest(date=wrong):
                code, out, err, plans, made = self.run_build(date=wrong)
                self.assertEqual(code, 2)
                self.assertIn("--date wants a date that exists, as YYYY-MM-DD", err)
                self.assertEqual((out, plans, made), ("", [], []))

    def test_a_failure_while_writing_says_that_docs_may_be_incomplete(self):
        self.guard.failing = "makedirs"
        code, out, err, plans, made = self.run_build(stub=False)
        self.assertEqual((code, out), (1, ""))
        self.assertRegex(err.strip(), r"^build failed: docs[/\\]assets: Permission denied\. docs/ may be incomplete "
                                      r"now: put that right and build again$")

    def test_a_failure_while_writing_that_is_no_error_of_the_system_says_so_too(self):
        code, out, err, plans, made = self.run_build(breaking=ValueError("embedded null byte"))
        self.assertEqual((code, out, len(plans), made), (1, "", 1, []))
        self.assertEqual(err.strip(), "build failed: a file or folder in docs/: embedded null byte. docs/ may be "
                                      "incomplete now: put that right and build again")


class Plan(SiteTest):
    def refused(self, message, *paths):
        with self.assertRaisesRegex(build.BuildError, message):
            build.check_plan([(path, "") for path in paths])

    def test_a_plan_inside_the_site_s_own_places_passes(self):
        build.check_plan([(os.path.join(build.OUT, "index.html"), ""), (os.path.join(build.OUT, "a", "b.html"), ""),
                          (os.path.join(build.OUT, "a", "c", "d.png"), b""), (build.LASTMOD, ""),
                          (os.path.join(build.WORK, "build.json"), ""),
                          (os.path.join(build.OUT, "a" * 255, "index.html"), "")])
        build.check_plan([])

    def test_a_file_outside_them_is_refused(self):
        for path in (os.path.join(build.ROOT, "stray.txt"), os.path.join(build.SRC, "site.json"), build.OUT,
                     os.path.join(os.path.dirname(build.ROOT), "docs", "index.html"),
                     os.path.join(build.OUT, "..", "src", "site.json")):
            with self.subTest(path=path):
                self.refused(r"^refusing to write .*: it is outside docs/, build/ and src/lastmod\.json$", path)

    def test_a_file_written_twice_is_refused(self):
        page = os.path.join(build.OUT, "index.html")
        self.refused(r"^docs[/\\]index\.html would be written twice", page, page)
        self.refused(r"^docs[/\\]index\.html would be written twice", os.path.join(build.OUT, "a", "..", "index.html"),
                     page)

    def test_two_files_that_differ_only_in_case_are_refused(self):
        self.refused(r"^docs[/\\]Index\.html and docs[/\\]index\.html are one file on some systems: they differ "
                     r"only in case or in the Unicode form of a letter$",
                     os.path.join(build.OUT, "Index.html"), os.path.join(build.OUT, "index.html"))

    def test_two_folders_that_differ_only_in_case_are_refused(self):
        self.refused(r"^docs[/\\]A and docs[/\\]a are one folder on some systems: they differ only in case or in the "
                     r"Unicode form of a letter$",
                     os.path.join(build.OUT, "A", "x.html"), os.path.join(build.OUT, "a", "y.html"))
        self.refused(r"^docs[/\\]n[/\\]Sub and docs[/\\]n[/\\]sub are one folder on some systems: ",
                     os.path.join(build.OUT, "n", "Sub", "x.html"), os.path.join(build.OUT, "n", "sub", "deep", "y.html"))

    def test_two_names_that_differ_only_in_the_unicode_form_of_a_letter_are_refused(self):
        one, two = "caf" + chr(0xE9), "cafe" + chr(0x301)         # the same word, the accent kept in two ways
        self.assertNotEqual(one, two)
        self.refused(r" are one file on some systems: they differ only in case or in the Unicode form of a letter$",
                     os.path.join(build.OUT, one + ".html"), os.path.join(build.OUT, two + ".html"))
        self.refused(r" are one folder on some systems: they differ only in case or in the Unicode form of a letter$",
                     os.path.join(build.OUT, one, "x.html"), os.path.join(build.OUT, two.upper(), "y.html"))
        build.check_plan([(os.path.join(build.OUT, one, "x.html"), ""), (os.path.join(build.OUT, one, "y.html"), "")])

    def test_a_name_that_is_a_file_and_a_folder_is_refused(self):
        file, below = os.path.join(build.OUT, "assets"), os.path.join(build.OUT, "assets", "x", "site.css")
        for order in ((file, below), (below, file)):
            with self.subTest(first=order[0]):
                self.refused(r"^docs[/\\]assets would be a file and a folder at once: docs[/\\]assets[/\\]x[/\\]"
                             r"site\.css needs it as a folder$", *order)

    def test_a_name_that_cannot_be_a_file_name_is_refused(self):
        for name in ("a" + chr(0) + "b", "a" + chr(0xD800)):
            with self.subTest(name=ascii(name)):
                self.refused("^" + re.escape(ascii(name)) + " cannot be the name of a file or folder: it holds a NUL "
                             "or half of a surrogate pair$", os.path.join(build.OUT, name, "index.html"))

    def test_a_name_longer_than_255_bytes_is_refused(self):
        self.refused(r"^a name that starts 'a{40}' is 300 bytes long, and most file systems take 255 at most$",
                     os.path.join(build.OUT, "a" * 300, "index.html"))
        self.refused(r" is 256 bytes long, ", os.path.join(build.OUT, chr(0xE9) * 128))      # two bytes each


class Messages(SiteTest):
    def test_an_error_is_named_by_its_file_only_when_it_carries_the_whole_path(self):
        full = PermissionError(errno.EACCES, "Permission denied", os.path.join(build.OUT, "assets"))
        bare = PermissionError(errno.EACCES, "Permission denied", "demo.svg")
        none = OSError("no space left")
        self.assertRegex(build.where_of(full, "a file"), r"^docs[/\\]assets$")
        self.assertEqual(build.where_of(bare, "a file or folder in docs/"), "a file or folder in docs/")
        self.assertEqual(build.where_of(none, "a file"), "a file")
        self.assertEqual(build.where_of(ValueError("embedded null byte"), "a file"), "a file")

    def test_the_reason_of_an_error_is_its_own_text(self):
        self.assertEqual(build.why(PermissionError(errno.EACCES, "Permission denied", "demo.svg")), "Permission denied")
        late = OSError("Cannot call rmtree on a symbolic link")
        late.filename = os.path.join(build.OUT)
        self.assertEqual(build.why(late), "Cannot call rmtree on a symbolic link")
        self.assertEqual(build.why(ValueError("embedded null byte")), "embedded null byte")
        self.assertEqual(build.why(OSError()), "OSError")

    def test_a_date_has_to_exist_and_be_written_in_ascii_digits(self):
        other_digits = "".join(chr(0x0660 + int(c)) if c.isdigit() else c for c in "2026-12-11")
        for right in ("2026-12-11", "2024-02-29", "0001-01-01"):
            self.assertTrue(build.is_date(right), right)
        for wrong in ("2026-02-30", "2026-13-45", "2026-00-10", "2025-02-29", "0000-01-01", "20261211", "2026-W50-5",
                      "2026-12-11T00:00", "2026-1-1", " 2026-12-11", "2026-12-11\n", "", other_digits, None, 20261211):
            self.assertFalse(build.is_date(wrong), ascii(wrong))


class ReadJson(SiteTest):
    def test_a_syntax_error_names_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = os.path.join(folder, "broken.json")
            with open(broken, "w", encoding="utf-8") as handle:
                handle.write('{"base_url": }')
            with self.assertRaisesRegex(build.BuildError, r"broken\.json is not valid JSON: Expecting value"):
                build.read_json(broken)

    def test_a_missing_file_names_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(build.BuildError, r"missing\.json: No such file or directory"):
                build.read_json(os.path.join(folder, "missing.json"))

    def test_a_file_of_the_site_is_named_by_its_path_in_the_repository(self):
        with self.assertRaisesRegex(build.BuildError, r"^src[/\\]no-such-file\.json: "):
            build.read_json(os.path.join(build.SRC, "no-such-file.json"))

    def test_half_of_a_surrogate_pair_names_the_file(self):
        first, second = chr(92) + "ud83d", chr(92) + "ude00"       # the two JSON escapes of one character
        with tempfile.TemporaryDirectory() as folder:
            half, whole = os.path.join(folder, "half.json"), os.path.join(folder, "whole.json")
            with open(half, "w", encoding="utf-8") as handle:
                handle.write('{"a": "%s"}' % first)
            with open(whole, "w", encoding="utf-8") as handle:
                handle.write('{"a": "%s%s"}' % (first, second))
            with self.assertRaisesRegex(build.BuildError, r"half\.json: a string in it holds half of a surrogate pair"):
                build.read_json(half)
            self.assertEqual(build.read_json(whole), {"a": chr(0x1F600)})


class ReadText(SiteTest):
    def test_a_missing_file_names_the_file(self):
        with self.assertRaisesRegex(build.BuildError, r"^src[/\\]no-such-file\.md: No such file or directory$"):
            build.read(os.path.join(build.SRC, "no-such-file.md"))

    def test_a_file_that_is_not_utf8_names_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            latin = os.path.join(folder, "latin.md")
            with open(latin, "wb") as handle:
                handle.write(b"caf\xe9\n")
            with self.assertRaisesRegex(build.BuildError, r"latin\.md is not UTF-8 text"):
                build.read(latin)

    def test_a_folder_where_a_file_is_carried_as_it_is_names_the_folder(self):
        with self.assertRaisesRegex(build.BuildError, r"^src[/\\]static: "):
            build.read_bytes(os.path.join(build.SRC, "static"))


if __name__ == "__main__":
    unittest.main()
