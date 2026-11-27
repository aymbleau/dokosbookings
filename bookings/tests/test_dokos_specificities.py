# Copyright (c) 2026, Dokos SAS and Contributors
# License: GNU General Public License v3. See license.txt
"""Regression guard for Dokos-specific customizations in bookings.

This module asserts fork customizations directly, so a future backport or
refactor cannot drop them again without a red test.

Coverage catalog — every identified specificity and where it is guarded.
"HERE" = a test in this module; otherwise the existing test file that exercises it.

Google Calendar
- portal booking inherits the resource calendar           -> test_resource_booking.TestGoogleCalendarSync.test_portal_booking_inherits_resource_google_calendar

Translations (bookings/locale/fr.po)
- fr.po has no duplicate msgid (a duplicate breaks msgfmt)  -> HERE (TestDokosFrenchTranslations)
- v5-dev-only French strings survive backports that resolve
  fr.po conflicts with -Xtheirs (MRs !815 and !863)      -> HERE (TestDokosFrenchTranslations)

Patches (bookings/patches.txt)
- every listed patch module exists on this branch; -Xtheirs
  on patches.txt drags develop-only entries (MR !885)     -> HERE (TestDokosPatchesList)

Workspace calendar (public/js/calendar_pages/workspace_calendar.js)
- v5 keeps the event color and its own "Not confirmed"
  style; -Xtheirs pulled in develop-only prepare_colors
  (bookings!903) with the hover-card backport (MR !912)   -> HERE (TestDokosWorkspaceCalendar)
  + inline // @dokos in that file
"""

import ast
import os
from collections import Counter

import frappe
from frappe.tests.utils import FrappeTestCase

# Strings that exist only on the v5 branches. Backports from develop that resolve
# fr.po conflicts to the upstream side remove them.
V5_ONLY_MSGIDS = (
	"Contract Occupancy Snapshot",
	"Show to website visitors who are not logged in",
	"When unchecked, only logged-in users can see the organizational chart",
	"Booked Places",
	"Each unit of the line quantity books one place on the resource",
	"Show only for the following companies",
	"Venue Management",
	"Refunded On",
)


def _read_po_entries(path):
	"""Return a list of (msgctxt, msgid, msgstr) tuples from a .po file."""
	entries = []
	current = {}
	key = None
	with open(path, encoding="utf-8") as f:
		for raw in f:
			line = raw.strip()
			if not line or line.startswith("#"):
				if "msgid" in current:
					entries.append(current)
					current, key = {}, None
				continue
			for keyword in ("msgctxt", "msgid", "msgstr"):
				if line.startswith(keyword + " "):
					if keyword in current and keyword != "msgstr":
						entries.append(current)
						current = {}
					key = keyword
					current[key] = ast.literal_eval(line[len(keyword) + 1 :])
					break
			else:
				if line.startswith('"') and key:
					current[key] += ast.literal_eval(line)
	if "msgid" in current:
		entries.append(current)
	return [(e.get("msgctxt"), e["msgid"], e.get("msgstr", "")) for e in entries if e["msgid"]]


class TestDokosFrenchTranslations(FrappeTestCase):
	"""@dokos: fr.po keeps v5-only strings and stays compilable after backports."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		path = os.path.join(frappe.get_app_path("bookings"), "locale", "fr.po")
		cls.entries = _read_po_entries(path)

	def test_no_duplicate_msgid(self):
		counts = Counter((ctxt, msgid) for ctxt, msgid, _ in self.entries)
		duplicates = [msgid for (_, msgid), n in counts.items() if n > 1]
		self.assertEqual(duplicates, [])

	def test_v5_only_strings_are_translated(self):
		translated = {msgid for _, msgid, msgstr in self.entries if msgstr}
		missing = [msgid for msgid in V5_ONLY_MSGIDS if msgid not in translated]
		self.assertEqual(missing, [])


class TestDokosPatchesList(FrappeTestCase):
	"""@dokos: patches.txt only lists patch modules that exist on this branch."""

	def test_every_patch_module_exists(self):
		app_path = frappe.get_app_path("bookings")
		with open(os.path.join(app_path, "patches.txt"), encoding="utf-8") as f:
			lines = [line.split("#", 1)[0].strip() for line in f]
		modules = [line for line in lines if line.startswith("bookings.")]
		missing = [
			module
			for module in modules
			if not os.path.exists(os.path.join(os.path.dirname(app_path), *module.split(".")) + ".py")
		]
		self.assertEqual(missing, [])


class TestDokosWorkspaceCalendar(FrappeTestCase):
	"""@dokos: the v5 workspace calendar keeps its own event colors (bookings!903 is develop-only)."""

	def test_events_keep_the_fork_colors(self):
		path = os.path.join(
			frappe.get_app_path("bookings"), "public", "js", "calendar_pages", "workspace_calendar.js"
		)
		with open(path, encoding="utf-8") as f:
			source = f.read()
		self.assertFalse("Calendar.prototype.prepare_colors" in source, "develop-only bookings!903 colors")
		self.assertTrue('event.backgroundColor = "var(--card-bg)";' in source, "v5 tentative style dropped")
