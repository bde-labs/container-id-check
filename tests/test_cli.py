import ast
import configparser
import io
import os
import random
import stat
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace

from container_id_check import cli
import hygiene

ROOT = Path(__file__).resolve().parent.parent
USAGE = "usage: python3 -B -m container_id_check FILE\n"
HELP = USAGE + "Check one saved container identification and print container or error.\n"


class Tests(unittest.TestCase):
    def invoke(self, args, reader):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(args, out, err, reader)
        return code, out.getvalue(), err.getvalue()

    def payload(self, data, expected, code=1):
        self.assertEqual(self.invoke(["file"], lambda path: ("file", data)),
                         (code, expected + "\n", ""))

    def usage(self, args):
        def fail(path):
            self.fail("reader called")
        self.assertEqual(self.invoke(args, fail), (2, "", USAGE))

    def help(self, flag):
        def fail(path):
            self.fail("reader called")
        self.assertEqual(self.invoke([flag], fail), (0, HELP, ""))

    def test_no_args_usage(self): self.usage([])
    def test_two_paths_usage(self): self.usage(["a", "b"])
    def test_unknown_flag_usage(self): self.usage(["--json"])
    def test_usage_hides_newline(self): self.usage(["secret\npath"])
    def test_help_short(self): self.help("-h")
    def test_help_long(self): self.help("--help")
    def test_help_with_extra_is_usage(self): self.usage(["-h", "file"])
    def test_filename_dash_is_read(self):
        calls = []
        def read(path):
            calls.append(path)
            return "file", b"BICU1234565\n"
        self.assertEqual(self.invoke(["-"], read), (0, "container BICU1234565\n", ""))
        self.assertEqual(calls, ["-"])
    def test_dash_n_is_not_opened(self): self.usage(["-n"])
    def test_missing_path_unreadable(self):
        def fail(path): raise OSError()
        self.assertEqual(self.invoke(["file"], fail), (1, "error unreadable\n", ""))
    def test_directory_unreadable(self):
        self.assertEqual(self.invoke([str(ROOT / "samples")], cli.read_file), (1, "error unreadable\n", ""))
    def test_symlink_not_followed(self):
        self.assertEqual(self.invoke(["file"], lambda p: ("symlink", b"BICU1234565")), (1, "error symlink\n", ""))
    def test_any_final_digit_passes(self):
        for digit in b"0123456789":
            data = b"BICU123456" + bytes([digit])
            with self.subTest(data=data): self.payload(data + b"\n", "container " + data.decode(), 0)
    def test_other_categories_fail(self):
        for letter in b"ABCDEFGHIKLMNOPQRSTVWXY":
            with self.subTest(letter=letter): self.payload(b"ABC" + bytes([letter]) + b"1234567\n", "error bad-category")
    def test_owner_i_and_o_pass(self):
        for data in (b"IIIU1234560", b"OOOU0000001"):
            with self.subTest(data=data): self.payload(data + b"\n", "container " + data.decode(), 0)
    def sample(self, name, data, output, code):
        path = ROOT / "samples" / name
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(self.invoke([str(path)], cli.read_file), (code, output + "\n", ""))
    def test_clean_sample(self): self.sample("clean.txt", b"BICU1234565\n", "container BICU1234565", 0)
    def test_failing_sample(self): self.sample("failing.txt", b"ABCA1234567\n", "error bad-category", 1)
    def module(self, module, sample, code, output):
        result = subprocess.run(["python3", "-B", "-m", module, sample], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (code, output + "\n", ""))
    def test_module_container_id_check(self): self.module("container_id_check", "samples/clean.txt", 0, "container BICU1234565")
    def test_module_container_id_check_cli(self): self.module("container_id_check.cli", "samples/failing.txt", 1, "error bad-category")
    def test_help_is_two_lines(self): self.help("--help")
    def test_no_argparse(self):
        for path in (ROOT / "container_id_check").glob("*.py"):
            self.assertNotIn("argparse", path.read_text())
    def test_no_digit_table(self):
        for path in list((ROOT / "container_id_check").glob("*.py")) + [ROOT / "README.md"]:
            for word in ("modulus", "letter_value", "weights"):
                self.assertNotIn(word, path.read_text())
    def test_pyproject_metadata(self):
        metadata = configparser.ConfigParser(interpolation=None, delimiters=("=",))
        metadata.optionxform = str
        metadata.read(ROOT / "pyproject.toml", encoding="utf-8")
        self.assertEqual(metadata.defaults(), {})
        expected = {
            "build-system": {
                "requires": ["setuptools>=77"],
                "build-backend": "setuptools.build_meta",
            },
            "project": {
                "name": "container-id-check",
                "version": "0.1.0",
                "description": "Check one saved container identification: owner letters, category U J or Z, and an unchecked final digit.",
                "readme": "README.md",
                "requires-python": ">=3.9",
                "license": "MIT",
                "dependencies": [],
                "keywords": ["container", "identification", "equipment-category", "owner-code", "offline", "checker"],
            },
            "project.scripts": {"container-id-check": "container_id_check.cli:main"},
            "project.urls": {
                "Homepage": "https://github.com/bde-labs/container-id-check",
                "Repository": "https://github.com/bde-labs/container-id-check",
                "Issues": "https://github.com/bde-labs/container-id-check/issues",
            },
            "tool.setuptools": {"packages": ["container_id_check"]},
        }
        for table, fields in expected.items():
            for key, value in fields.items():
                with self.subTest(table=table, key=key):
                    self.assertEqual(ast.literal_eval(metadata[table][key]), value)
    def test_readme_opens_with_problem(self):
        lines = (ROOT / "README.md").read_text().splitlines()
        self.assertEqual(next(line for line in lines if line.strip()), "A saved container identification is eleven characters, and the final digit is present but not calculated.")
    def test_samples_are_lf_only(self):
        for path in (ROOT / "samples").iterdir():
            data = path.read_bytes()
            data.decode("ascii")
            self.assertTrue(data.endswith(b"\n") and not data.endswith(b"\n\n"))
            self.assertNotIn(b"\r", data)
    def test_hygiene_real_tree(self): self.assertTrue(hygiene.scan(str(ROOT)))
    def fake_scan(self, name, mode, data=b"", children=None):
        def lstat(path): return SimpleNamespace(st_mode=stat.S_IFDIR if path == "." else mode)
        def listdir(path):
            if path != ".": self.fail("skipped directory read")
            return [name]
        def read(path):
            if name == ".git": self.fail("skipped file read")
            return data
        return hygiene.scan(".", listdir, lstat, read)
    def test_hygiene_skip_git_directory(self): self.assertTrue(self.fake_scan(".git", stat.S_IFDIR))
    def test_hygiene_skip_git_file(self): self.assertTrue(self.fake_scan(".git", stat.S_IFREG))
    def test_hygiene_reject_git_symlink(self): self.assertFalse(self.fake_scan(".git", stat.S_IFLNK))
    def test_hygiene_reject_pycache_and_nul(self):
        for name, mode, data in (("__pycache__", stat.S_IFDIR, b""), ("f", stat.S_IFREG, b"\0"), ("f", stat.S_IFREG, b"\xff"), ("f", stat.S_IFLNK, b"")):
            with self.subTest(name=name, data=data, mode=mode): self.assertFalse(self.fake_scan(name, mode, data))
    def test_fuzz_shape(self):
        rng = random.Random(3134)
        letters, digits, categories = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ", b"0123456789", b"UJZ"
        choice = lambda seq: bytes([rng.choice(seq)])
        for index in range(400):
            kind = index % 5
            if kind == 0:
                data = b"".join(choice(letters) for _ in range(3)) + choice(categories) + b"".join(choice(digits) for _ in range(7))
                expected, code = "container " + data.decode(), 0
            elif kind == 1:
                data = b"A" * rng.randrange(0, 64) + b"!"
                expected, code = "error bad-char", 1
            elif kind == 2:
                length = rng.choice([n for n in range(65) if n != 11])
                data = b"".join(choice(letters + digits) for _ in range(length))
                expected, code = "error bad-length", 1
            elif kind == 3:
                data = b"1BCU1234567" if rng.randrange(2) else b"ABCU123456A"
                expected, code = "error bad-shape", 1
            else:
                data = b"ABC" + choice(b"ABCDEFGHIKLMNOPQRSTVWXY") + b"1234567"
                expected, code = "error bad-category", 1
            with self.subTest(index=index): self.payload(data, expected, code)


CASES = {
    "no_trailing_lf_passes": (b"BICU1234565", "container BICU1234565", 0),
    "sixty_five_bytes_too_large": (b"A" * 65, "error too-large", 1),
    "sixty_four_letters_bad_length": (b"A" * 64, "error bad-length", 1),
    "sixty_four_spaces_bad_char": (b" " * 64, "error bad-char", 1),
    "sixty_five_spaces_too_large": (b" " * 65, "error too-large", 1),
    "sixty_four_digits_and_lf_too_large": (b"0" * 64 + b"\n", "error too-large", 1),
    "empty_bad_length": (b"", "error bad-length", 1),
    "lone_lf_bad_length": (b"\n", "error bad-length", 1),
    "ten_chars_bad_length": (b"BICU123456\n", "error bad-length", 1),
    "twelve_allowed_bad_length": (b"BICU12345655\n", "error bad-length", 1),
    "lowercase_bad_char": (b"bicu1234565\n", "error bad-char", 1),
    "short_lowercase_bad_char": (b"bicu123456\n", "error bad-char", 1),
    "spaced_example_bad_char": (b"BICU 123456 5\n", "error bad-char", 1),
    "hyphen_bad_char": (b"BICU-1234565\n", "error bad-char", 1),
    "trailing_space_bad_char": (b"BICU1234565 \n", "error bad-char", 1),
    "crlf_bad_char": (b"BICU1234565\r\n", "error bad-char", 1),
    "two_lf_bad_char": (b"BICU1234565\n\n", "error bad-char", 1),
    "nul_in_record_bad_char": (b"BICU123\x00565", "error bad-char", 1),
    "fullwidth_digit_bad_char": (b"BICU123456\xef\xbc\x93", "error bad-char", 1),
    "arabic_indic_digit_bad_char": (b"ABCU123456\xd9\xa1", "error bad-char", 1),
    "accented_letter_bad_char": (b"ABC\xc3\x891234567", "error bad-char", 1),
    "theoretical_passes": (b"BICU1234565\n", "container BICU1234565", 0),
    "category_j_passes": (b"ABCJ0000000\n", "container ABCJ0000000", 0),
    "category_z_passes": (b"ABCZ1234567\n", "container ABCZ1234567", 0),
    "bad_category": (b"ABCA1234567\n", "error bad-category", 1),
    "check_letter_bad_shape": (b"BICU123456A\n", "error bad-shape", 1),
    "digit_in_category_slot_bad_shape": (b"BIC11234567\n", "error bad-shape", 1),
    "digit_in_owner_bad_shape": (b"1BCU1234567\n", "error bad-shape", 1),
    "letter_in_serial_bad_shape": (b"ABCU12345A7\n", "error bad-shape", 1),
    "shape_wins_over_category": (b"ABCA123456A\n", "error bad-shape", 1),
    "eleven_letters_bad_shape": (b"ABCDEFGHIJK\n", "error bad-shape", 1),
    "eleven_digits_bad_shape": (b"12345678901\n", "error bad-shape", 1),
    "owner_may_use_category_letters": (b"UUUU1234562\n", "container UUUU1234562", 0),
}


def make_test(data, expected, code):
    def test(self): self.payload(data, expected, code)
    return test


for name, case in CASES.items():
    setattr(Tests, "test_" + name, make_test(*case))
