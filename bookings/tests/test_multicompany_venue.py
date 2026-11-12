# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe

from bookings.bookings.doctype.booking_settings.booking_settings import (
	MULTICOMPANY_COOKIE_NAME,
	MULTICOMPANY_FLAG_NAME,
)
from bookings.bookings.utils import multicompany
from bookings.tests.test_multicompany import with_cookies
from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.resource import _get_resources
from bookings.ui.api_handlers.resource_group import (
	_filter_groups_for_company,
	get_resource_group,
	list_resource_groups,
)

COMPANY_A = "_Test Company"
COMPANY_B = "_Test Company 3"
COMPANY_NOT_ALLOWED = "_Test Company 1"
PREFIX = "_Test MCV"


class TestMulticompanyVenue(BookingsTestSuite):
	"""Multi-company rules of the bookings portal. Booking Settings is changed in memory only."""

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")

		self.settings = frappe.get_doc(frappe.get_single("Booking Settings").as_dict())
		self.settings.enable_multi_companies = 1
		self.settings.cart_company = COMPANY_A
		self.settings.cart_settings_overrides = []
		for company, label in ((COMPANY_A, "Site A"), (COMPANY_B, None)):
			self.settings.append("cart_settings_overrides", {"company": company, "_label": label})

		self.settings_patch = patch.object(multicompany, "get_settings", return_value=self.settings)
		self.settings_patch.start()
		self.addCleanup(self.settings_patch.stop)
		self.reset_flags()

		self.venue_a = self.make_venue("Venue A", COMPANY_A)
		self.venue_a2 = self.make_venue("Venue A2", COMPANY_A)
		self.venue_b = self.make_venue("Venue B", COMPANY_B)
		self.venue_other = self.make_venue("Venue Other", COMPANY_NOT_ALLOWED)

		self.group_untagged = self.make_item_group("Untagged")
		self.group_a = self.make_item_group("A", [COMPANY_A])
		self.group_venues = self.make_item_group("Venues")
		self.item_untagged = self.make_item("Untagged", self.group_untagged)
		self.item_a = self.make_item("A", self.group_a, [COMPANY_A])
		self.item_b = self.make_item("B", self.group_untagged, [COMPANY_B])
		# Resources linked to a venue: visible only at this venue once a venue is chosen.
		self.item_at_a = self.make_item("At A", self.group_venues, venue=self.venue_a)
		self.item_at_a2 = self.make_item("At A2", self.group_venues, venue=self.venue_a2)

	def reset_flags(self):
		frappe.flags.pop(MULTICOMPANY_FLAG_NAME, None)
		frappe.flags.pop(multicompany.VENUE_FLAG_NAME, None)

	def tag(self, doctype, name, companies):
		for idx, company in enumerate(companies or [], start=1):
			frappe.get_doc(
				{
					"doctype": "Booking Selected Company",
					"parent": name,
					"parenttype": doctype,
					"parentfield": "only_companies",
					"idx": idx,
					"company": company,
				}
			).db_insert()

	def make_item_group(self, suffix, companies=None):
		name = f"{PREFIX} Group {suffix} {frappe.generate_hash(length=6)}"
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": name,
				"parent_item_group": frappe.db.get_value("Item Group", {"parent_item_group": ""}),
				"show_in_website": 1,
				"route": frappe.scrub(name),
			}
		).insert()
		self.tag("Item Group", name, companies)
		return name

	def make_item(self, suffix, item_group, companies=None, venue=None):
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"{PREFIX} Item {suffix} {frappe.generate_hash(length=6)}",
				"item_group": item_group,
				"is_stock_item": 0,
				"stock_uom": "Nos",
			}
		).insert()
		self.tag("Item", item.name, companies)

		frappe.flags.no_uom_validation = True
		self.addCleanup(frappe.flags.pop, "no_uom_validation", None)
		frappe.get_doc(
			{
				"doctype": "Booking Resource",
				"label": item.name,
				"item": item.name,
				"item_group": item_group,
				"venue": venue,
				"published": 1,
				"simultaneous_bookings_allowed": 1,
			}
		).insert()
		return item.name

	def make_venue(self, label, company):
		return (
			frappe.get_doc(
				{
					"doctype": "Booking Venue",
					"label": f"{PREFIX} {label} {frappe.generate_hash(length=6)}",
					"company": company,
				}
			)
			.insert()
			.name
		)

	def resource_items(self):
		return {r["item_code"] for r in _get_resources()["items"]} & {
			self.item_untagged,
			self.item_a,
			self.item_b,
		}

	def venue_resource_items(self):
		return {r["item_code"] for r in _get_resources()["items"]} & {
			self.item_untagged,
			self.item_at_a,
			self.item_at_a2,
		}

	def choose_venue(self, venue):
		frappe.request.cookies[multicompany.VENUE_COOKIE_NAME] = venue
		self.reset_flags()

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_A})
	def test_catalogue_is_filtered_by_venue(self):
		self.choose_venue(self.venue_a)
		self.assertEqual(self.venue_resource_items(), {self.item_untagged, self.item_at_a})

		self.choose_venue(self.venue_a2)
		self.assertEqual(self.venue_resource_items(), {self.item_untagged, self.item_at_a2})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_A})
	def test_resources_with_a_venue_are_visible_without_a_chosen_venue(self):
		self.choose_venue(None)
		self.assertEqual(self.venue_resource_items(), {self.item_untagged, self.item_at_a, self.item_at_a2})

	def test_resource_groups_count_only_resources_of_the_venue(self):
		groups = [frappe._dict(name=self.group_venues)]
		counts = {g.name: g.n_resources for g in _filter_groups_for_company(groups, COMPANY_A, self.venue_a)}
		self.assertEqual(counts, {self.group_venues: 1})

		groups = [frappe._dict(name=self.group_venues)]
		counts = {g.name: g.n_resources for g in _filter_groups_for_company(groups, COMPANY_A)}
		self.assertEqual(counts, {self.group_venues: 2})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_A})
	def test_resource_of_another_venue_cannot_be_booked(self):
		self.choose_venue(self.venue_a)
		at_a = frappe.get_doc("Booking Resource", {"item": self.item_at_a})
		at_a2 = frappe.get_doc("Booking Resource", {"item": self.item_at_a2})

		multicompany.validate_resource_for_company(at_a)
		self.assertRaises(frappe.ValidationError, multicompany.validate_resource_for_company, at_a2)

		frappe.set_user("Guest")
		from bookings.ui.api_handlers.resource import get_resource

		self.assertRaises(frappe.DoesNotExistError, get_resource, at_a2.name)
		self.assertEqual(get_resource(at_a.name)["name"], at_a.name)

	def test_untagged_records_are_visible_for_every_company(self):
		names = [self.item_untagged, self.item_a, self.item_b]
		self.assertEqual(
			multicompany.get_visible_names("Item", names, COMPANY_A), {self.item_untagged, self.item_a}
		)
		self.assertEqual(
			multicompany.get_visible_names("Item", names, COMPANY_B), {self.item_untagged, self.item_b}
		)
		self.assertEqual(multicompany.get_visible_names("Item", names, None), set(names))

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_B})
	def test_catalogue_is_filtered_by_company(self):
		self.assertEqual(self.resource_items(), {self.item_untagged, self.item_b})

		groups = [frappe._dict(name=name) for name in (self.group_untagged, self.group_a)]
		counts = {g.name: g.n_resources for g in _filter_groups_for_company(groups, COMPANY_B)}
		self.assertEqual(counts, {self.group_untagged: 2})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_B})
	def test_item_group_pages_are_filtered_by_company(self):
		if not frappe.db.has_column("Item Group", "route"):
			self.skipTest("Item Group website fields come from webshop")

		groups = {g.name: g.n_resources for g in list_resource_groups()}
		self.assertNotIn(self.group_a, groups)
		self.assertEqual(groups.get(self.group_untagged), 2)

		frappe.set_user("Guest")
		self.assertRaises(frappe.ValidationError, get_resource_group, frappe.scrub(self.group_a))

	@with_cookies({})
	def test_catalogue_uses_the_default_company_without_venue(self):
		self.assertEqual(self.resource_items(), {self.item_untagged, self.item_a})

	def test_catalogue_is_not_filtered_when_disabled(self):
		self.settings.enable_multi_companies = 0
		self.assertEqual(self.resource_items(), {self.item_untagged, self.item_a, self.item_b})
		self.assertEqual(multicompany.get_portal_context(), {"enabled": False})

	@with_cookies({})
	def test_select_venue_sets_the_company(self):
		venue = multicompany.select_venue(self.venue_b)

		self.assertEqual(venue["company"], COMPANY_B)
		cookies = frappe.local.cookie_manager.cookies
		self.assertEqual(cookies[MULTICOMPANY_COOKIE_NAME]["value"], COMPANY_B)
		self.assertEqual(cookies[multicompany.VENUE_COOKIE_NAME]["value"], self.venue_b)
		self.assertEqual(self.settings.multicompany_get_current_company(), COMPANY_B)
		self.assertEqual(multicompany.get_catalogue_company(), COMPANY_B)

	@with_cookies({})
	def test_venue_of_a_company_not_allowed_is_refused(self):
		self.assertRaises(frappe.DoesNotExistError, multicompany.select_venue, self.venue_other)

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_A})
	def test_portal_context_lists_the_venues_of_allowed_companies(self):
		frappe.request.cookies[multicompany.VENUE_COOKIE_NAME] = self.venue_a
		context = multicompany.get_portal_context()

		venues = {v["name"]: v for v in context["venues"]}
		self.assertTrue(context["enabled"])
		self.assertIn(self.venue_a, venues)
		self.assertIn(self.venue_b, venues)
		self.assertNotIn(self.venue_other, venues)
		self.assertEqual(venues[self.venue_a]["company_label"], "Site A")
		self.assertEqual(context["current_venue"]["name"], self.venue_a)

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_B})
	def test_venue_cookie_of_another_company_is_ignored(self):
		frappe.request.cookies[multicompany.VENUE_COOKIE_NAME] = self.venue_a
		self.assertIsNone(multicompany.get_current_venue())

	@with_cookies({})
	def test_invalid_company_in_url_does_not_redirect(self):
		with patch.dict(frappe.form_dict, {"selected_company": "Not A Company"}):
			multicompany.read_request_venue()
		self.assertFalse(frappe.local.flags.redirect_location)
		self.assertIsNone(self.settings.multicompany_get_current_company())

	@with_cookies({})
	def test_venue_in_url_selects_the_venue(self):
		with patch.dict(frappe.form_dict, {"venue": self.venue_b}):
			multicompany.read_request_venue()
		self.assertEqual(self.settings.multicompany_get_current_company(), COMPANY_B)

	@with_cookies({MULTICOMPANY_COOKIE_NAME: COMPANY_A})
	def test_hidden_resource_cannot_be_booked(self):
		resource = frappe.get_doc("Booking Resource", {"item": self.item_b})
		self.assertRaises(frappe.ValidationError, multicompany.validate_resource_for_company, resource)
		multicompany.validate_resource_for_company(frappe.get_doc("Booking Resource", {"item": self.item_a}))

	def test_cart_drops_lines_of_another_company_and_reports_them(self):
		frappe.set_user("test@example.com")
		multicompany.pop_dropped_items()
		quotation = frappe.get_doc(
			{
				"doctype": "Quotation",
				"order_type": "Shopping Cart",
				"company": COMPANY_A,
				"items": [
					{"item_code": self.item_untagged, "item_name": "Untagged line", "qty": 1},
					{"item_code": self.item_b, "item_name": "Company B line", "qty": 1},
				],
			}
		)

		quotation.validate_multicompany_items()

		self.assertEqual([i.item_code for i in quotation.items], [self.item_untagged])
		self.assertEqual(multicompany.pop_dropped_items(), ["Company B line"])
		self.assertEqual(multicompany.pop_dropped_items(), [])
