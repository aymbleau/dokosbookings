# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

import unittest
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from bookings.controllers import raven
from bookings.tests.utils import BookingsTestSuite

MODULE = "bookings.controllers.raven"


def _settings(**kwargs):
	values = {"enabled": 1, "member_role": "Customer", "workspace": "Community"}
	values.update(kwargs)
	return frappe._dict(values)


class UnitTestRavenIntegration(UnitTestCase):
	"""Portal members in Raven: rules that need no Raven install."""

	def test_supported_versions(self):
		self.assertTrue(raven.is_supported_version("3.2.0"))
		self.assertTrue(raven.is_supported_version("4.0.0-dev"))
		self.assertFalse(raven.is_supported_version("2.8.12"))
		self.assertFalse(raven.is_supported_version(None))
		self.assertFalse(raven.is_supported_version("develop"))

	def test_status_when_raven_is_missing_or_too_old(self):
		with patch(f"{MODULE}.frappe.get_installed_apps", return_value=["frappe"]):
			self.assertEqual(raven.get_raven_status(), ("not_installed", None))

		with (
			patch(f"{MODULE}.frappe.get_installed_apps", return_value=["frappe", "raven"]),
			patch(f"{MODULE}.get_raven_version", return_value="2.8.12"),
		):
			self.assertEqual(raven.get_raven_status(), ("too_old", "2.8.12"))
			self.assertIn("2.8.12", raven.get_raven_status_message("too_old", "2.8.12"))

	def test_enabling_without_raven_asks_to_install_it(self):
		settings = frappe.get_doc({"doctype": "Booking Settings", "raven_enabled": 1, "links": []})
		with patch(f"{MODULE}.get_raven_status", return_value=("not_installed", None)):
			with self.assertRaises(frappe.ValidationError) as error:
				raven.validate_settings(settings)
		self.assertIn("Raven", str(error.exception))

	def test_enabling_adds_one_chat_link(self):
		settings = frappe.get_doc(
			{"doctype": "Booking Settings", "raven_enabled": 1, "raven_member_role": "Customer", "links": []}
		)
		with (
			patch(f"{MODULE}.get_raven_status", return_value=("ok", "3.2.0")),
			patch(f"{MODULE}.validate_workspace"),
		):
			raven.validate_settings(settings)
			raven.validate_settings(settings)

		links = [row for row in settings.links if row.url == "/raven"]
		self.assertEqual(len(links), 1)
		self.assertEqual(links[0].limit_to_role, "Customer")

	def test_public_workspace_is_refused(self):
		with patch(f"{MODULE}.frappe.db.get_value", return_value="Public"):
			with self.assertRaises(frappe.ValidationError):
				raven.validate_workspace("Team")

	def test_only_a_raven_user_can_create_the_workspace(self):
		with (
			patch(f"{MODULE}.frappe.db.get_value", return_value=None),
			patch(f"{MODULE}.frappe.db.exists", return_value=False),
		):
			with self.assertRaises(frappe.ValidationError):
				raven.validate_workspace("Community")

		with (
			patch(f"{MODULE}.frappe.db.get_value", return_value=None),
			patch(f"{MODULE}.frappe.db.exists", return_value=True),
		):
			raven.validate_workspace("Community")

		with patch(f"{MODULE}.frappe.db.get_value", return_value="Private"):
			raven.validate_workspace("Community")

	def test_member_gets_raven_role(self):
		user = frappe.get_doc(
			{"doctype": "User", "email": "member@example.com", "user_type": "Website User", "enabled": 1}
		)
		user.append("roles", {"role": "Customer"})

		with patch(f"{MODULE}.is_active", return_value=True), patch(f"{MODULE}.get_settings", _settings):
			raven.on_user_validate(user)
			raven.on_user_validate(user)

		self.assertEqual([row.role for row in user.roles], ["Customer", raven.RAVEN_ROLE])

	def test_staff_and_non_members_are_not_touched(self):
		staff = frappe.get_doc({"doctype": "User", "user_type": "System User", "enabled": 1})
		staff.append("roles", {"role": "Customer"})
		visitor = frappe.get_doc({"doctype": "User", "user_type": "Website User", "enabled": 1})
		visitor.append("roles", {"role": "Supplier"})

		with patch(f"{MODULE}.is_active", return_value=True), patch(f"{MODULE}.get_settings", _settings):
			raven.on_user_validate(staff)
			raven.on_user_validate(visitor)

		self.assertNotIn(raven.RAVEN_ROLE, [row.role for row in staff.roles])
		self.assertNotIn(raven.RAVEN_ROLE, [row.role for row in visitor.roles])

	def test_member_is_kept_in_the_community_workspace(self):
		community = frappe._dict(doctype="Raven Workspace", name="Community")
		team = frappe._dict(doctype="Raven Workspace", name="Team")
		team_channel = frappe._dict(workspace="Team")
		community_channel = frappe._dict(workspace="Community")
		direct_message = frappe._dict(workspace=None)

		with patch(f"{MODULE}._restricts", return_value="Community"):
			self.assertTrue(raven.workspace_has_permission(community, "read"))
			self.assertFalse(raven.workspace_has_permission(team, "read"))
			self.assertFalse(raven.workspace_member_has_permission(team_channel, "create"))
			self.assertTrue(raven.workspace_member_has_permission(community_channel, "create"))
			self.assertTrue(raven.channel_has_permission(community_channel, "read"))
			self.assertFalse(raven.channel_has_permission(team_channel, "read"))
			self.assertTrue(raven.channel_has_permission(direct_message, "create"))
			self.assertIn("'Community'", raven.raven_user_query_conditions())

	def test_rules_do_not_apply_to_staff(self):
		team = frappe._dict(doctype="Raven Workspace", name="Team")
		with patch(f"{MODULE}._restricts", return_value=None):
			# Falsy denies in a has_permission hook: the rules must return True.
			self.assertIs(raven.workspace_has_permission(team, "read"), True)
			self.assertIs(
				raven.workspace_member_has_permission(frappe._dict(workspace="Team"), "create"), True
			)
			self.assertIs(raven.channel_has_permission(frappe._dict(workspace="Team"), "read"), True)
			self.assertEqual(raven.raven_user_query_conditions(), "")


@unittest.skipUnless(raven.raven_available(), "Raven 3 is not installed")
class TestRavenIntegration(BookingsTestSuite):
	"""End to end with Raven 3 installed."""

	WORKSPACE = "_Test Bookings Community"

	def setUp(self):
		super().setUp()
		self.settings = frappe.get_doc("Booking Settings")
		self.original = {
			field: self.settings.get(field)
			for field in ("raven_enabled", "raven_member_role", "raven_workspace")
		}
		self.settings.update(
			{"raven_enabled": 1, "raven_member_role": "Customer", "raven_workspace": self.WORKSPACE}
		)
		with patch(f"{MODULE}.frappe.enqueue"):
			self.settings.save()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDown()

	def make_member(self, email):
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": "Member", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		user.add_roles("Customer")
		return user.reload()

	def test_enabling_configures_raven(self):
		self.assertEqual(frappe.db.get_value("Raven Workspace", self.WORKSPACE, "type"), "Private")
		self.assertEqual(frappe.db.get_value("Role", raven.RAVEN_ROLE, "desk_access"), 0)
		self.assertTrue(any(row.url == "/raven" for row in self.settings.links))

	def test_member_joins_the_community_and_stays_a_website_user(self):
		user = self.make_member("_test_raven_member@example.com")

		self.assertEqual(user.user_type, "Website User")
		self.assertIn(raven.RAVEN_ROLE, frappe.get_roles(user.name))
		self.assertTrue(
			frappe.db.exists("Raven Workspace Member", {"workspace": self.WORKSPACE, "user": user.name})
		)

	def test_member_cannot_join_another_workspace(self):
		user = self.make_member("_test_raven_outsider@example.com")
		other = frappe.get_doc(
			{"doctype": "Raven Workspace", "workspace_name": "_Test Team Workspace", "type": "Public"}
		).insert(ignore_permissions=True)

		frappe.set_user(user.name)
		self.assertFalse(frappe.has_permission("Raven Workspace", "read", other.name))
		self.assertTrue(frappe.has_permission("Raven Workspace", "read", self.WORKSPACE))
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				{"doctype": "Raven Workspace Member", "workspace": other.name, "user": user.name}
			).insert()
