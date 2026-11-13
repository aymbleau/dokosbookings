"""The portal (front/src, bookings/ui) must show translatable English strings, not French ones."""

import re
import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
FRONT_SRC = APP_ROOT / "front" / "src"
UI_PY = APP_ROOT / "bookings" / "ui"

FRENCH_LETTERS = re.compile(r"[àâçéèêëîïôûùüÿœÀÂÇÉÈÊËÎÏÔÛÙÜŒ]")
# Literal arguments of the translation functions: their text is a msgid, it may hold anything.
TRANSLATED_LITERAL = re.compile(r"""\b_{1,2}\(\s*(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")
JS_COMMENTS = re.compile(r"/\*.*?\*/|<!--.*?-->|(?<![:\"'])//[^\n]*", re.S)
PY_COMMENTS = re.compile(r"#[^\n]*")


def find_french_lines(path: Path, comments: re.Pattern) -> list[str]:
	code = path.read_text(encoding="utf-8")
	code = TRANSLATED_LITERAL.sub("__()", code)
	code = comments.sub(lambda m: "\n" * m.group(0).count("\n"), code)
	return [
		f"{path.relative_to(APP_ROOT)}:{lineno}: {line.strip()}"
		for lineno, line in enumerate(code.splitlines(), start=1)
		if FRENCH_LETTERS.search(line)
	]


class TestPortalTranslations(unittest.TestCase):
	def test_portal_front_end_has_no_hard_coded_french(self):
		offenders = []
		for pattern in ("*.vue", "*.ts", "*.js"):
			for path in sorted(FRONT_SRC.rglob(pattern)):
				offenders += find_french_lines(path, JS_COMMENTS)
		self.assertEqual(
			offenders, [], "Wrap these strings in __() with an English msgid:\n" + "\n".join(offenders)
		)

	def test_portal_api_has_no_hard_coded_french(self):
		offenders = []
		for path in sorted(UI_PY.rglob("*.py")):
			if not path.name.startswith("test_"):
				offenders += find_french_lines(path, PY_COMMENTS)
		self.assertEqual(
			offenders, [], "Wrap these strings in _() with an English msgid:\n" + "\n".join(offenders)
		)

	def test_typescript_strings_are_extracted(self):
		"""front/src/**.ts files are not in Frappe's default extractor map: babel_extractors.csv adds them."""
		import frappe
		from babel.messages.extract import extract_from_dir
		from frappe.gettext.translate import PYTHON_KEYWORDS, get_method_map

		method_map = get_method_map("bookings") + get_method_map("frappe")
		root = Path(frappe.get_app_path("bookings")).parent

		def only_front_src(dirpath):
			relative = Path(dirpath).relative_to(root).as_posix()
			return relative == "." or "front/src".startswith(relative) or relative.startswith("front/src")

		messages = {
			message
			for filename, _lineno, message, _comments, _context in extract_from_dir(
				root, method_map, directory_filter=only_front_src, keywords=PYTHON_KEYWORDS
			)
			if filename.endswith(".ts")
		}
		self.assertIn("Contracts and subscriptions", messages)
