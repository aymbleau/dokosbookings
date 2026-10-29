from unittest.mock import patch

import frappe

from bookings.tests.utils import BookingsTestSuite

BOOKING_RESOURCE = {
	"doctype": "Booking Resource",
	"label": "_Test Meeting Room",
	"item_group": "_Test Item Group",
	"simultaneous_bookings_allowed": 2,
}


class TestPostprocessResourceLabel(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		if not frappe.db.exists("Item Group", "_Test Item Group"):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": "_Test Item Group"}).insert(
				ignore_permissions=True
			)
		if not frappe.db.exists("Booking Resource", {"label": "_Test Meeting Room"}):
			frappe.get_doc(BOOKING_RESOURCE).insert(ignore_permissions=True)

	def test_adds_label_from_booking_resource(self):
		from bookings.ui.api_handlers.list import _postprocess_add_resource_label

		resource_name = frappe.db.get_value("Booking Resource", {"label": "_Test Meeting Room"}, "name")
		docs = [{"booking_resource": resource_name}]
		_postprocess_add_resource_label("Resource Booking", docs)
		self.assertEqual(docs[0]["label"], "_Test Meeting Room")

	def test_handles_empty_list(self):
		from bookings.ui.api_handlers.list import _postprocess_add_resource_label

		docs = []
		_postprocess_add_resource_label("Resource Booking", docs)
		self.assertEqual(docs, [])


class TestListEndpoints(BookingsTestSuite):
	"""Verify response shape of list endpoints used by the portal."""

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	@patch("bookings.ui.api_handlers.event_registration.ui_get_party", return_value=None)
	def test_list_event_registrations(self, _mock):
		from bookings.ui.api_handlers.event_registration import list_event_registrations

		result = list_event_registrations(filters={"filter_type": "upcoming"})
		self.assertIsInstance(result, list)

	@patch("bookings.ui.api_handlers.event_registration.ui_get_party", return_value=None)
	def test_list_event_registrations_accepts_pagination_params(self, _mock):
		from bookings.ui.api_handlers.event_registration import list_event_registrations

		result = list_event_registrations(
			limit_start=0,
			limit_page_length=10,
			filters={"filter_type": "past"},
		)
		self.assertIsInstance(result, list)

	@patch("bookings.ui.api_handlers.booking.ui_get_party", return_value=None)
	def test_list_bookings(self, _mock):
		from bookings.ui.api_handlers.booking import list_bookings

		result = list_bookings()
		self.assertIsInstance(result, list)

	def test_list_events_returns_category_and_venue_labels(self):
		from bookings.ui.api_handlers.event import list_events

		if not frappe.db.exists("Booking Event Category", "_Test Category"):
			frappe.get_doc({"doctype": "Booking Event Category", "label": "_Test Category"}).insert(
				ignore_permissions=True
			)
		if not frappe.db.exists("Booking Venue", "_Test Venue"):
			frappe.get_doc({"doctype": "Booking Venue", "label": "_Test Venue"}).insert(
				ignore_permissions=True
			)

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "_Test Event With Filters",
				"starts_on": frappe.utils.now_datetime(),
				"ends_on": frappe.utils.add_to_date(frappe.utils.now_datetime(), hours=1),
				"event_type": "Public",
				"published": 1,
				"category": "_Test Category",
				"venue": "_Test Venue",
			}
		).insert(ignore_permissions=True)

		try:
			result = list_events()
			matching = [e for e in result if e["id"] == event.name]
			self.assertEqual(len(matching), 1)
			self.assertEqual(matching[0]["category_label"], "_Test Category")
			self.assertEqual(matching[0]["venue_label"], "_Test Venue")
		finally:
			event.delete(force=True)

	def test_list_events_empty_category_and_venue(self):
		from bookings.ui.api_handlers.event import list_events

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "_Test Event No Filters",
				"starts_on": frappe.utils.now_datetime(),
				"ends_on": frappe.utils.add_to_date(frappe.utils.now_datetime(), hours=1),
				"event_type": "Public",
				"published": 1,
			}
		).insert(ignore_permissions=True)

		try:
			result = list_events()
			matching = [e for e in result if e["id"] == event.name]
			self.assertEqual(len(matching), 1)
			self.assertEqual(matching[0]["category_label"], "")
			self.assertEqual(matching[0]["venue_label"], "")
		finally:
			event.delete(force=True)

	def test_list_events_skips_unpublished_events(self):
		"""A desk Event that is Public but not published must stay out of the portal."""
		from bookings.ui.api_handlers.event import list_events

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "_Test Unpublished Event",
				"starts_on": frappe.utils.now_datetime(),
				"ends_on": frappe.utils.add_to_date(frappe.utils.now_datetime(), hours=1),
				"event_type": "Public",
				"published": 0,
			}
		).insert(ignore_permissions=True)

		try:
			result = list_events()
			self.assertEqual([e for e in result if e["id"] == event.name], [])
		finally:
			event.delete(force=True)


class TestEventAttachments(BookingsTestSuite):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_get_event_returns_only_downloadable_public_files(self):
		from bookings.ui.api_handlers.event import get_event

		event = frappe.get_doc(
			{
				"doctype": "Event",
				"subject": "_Test Event With Attachments",
				"starts_on": frappe.utils.now_datetime(),
				"ends_on": frappe.utils.add_to_date(frappe.utils.now_datetime(), hours=1),
				"event_type": "Public",
				"image": "https://example.com/cover.png",
				"description": '<p><img src="https://example.com/inline.png"></p>',
			}
		).insert(ignore_permissions=True)

		for url, is_private in [
			("https://example.com/programme.pdf", 0),
			("https://example.com/internal.pdf", 1),
			("https://example.com/cover.png", 0),
			("https://example.com/inline.png", 0),
		]:
			self._attach(event, url, is_private)

		with patch("bookings.ui.api_handlers.event.ui_get_party", return_value=None):
			result = get_event(event.name)

		self.assertEqual([f.file_url for f in result["attachments"]], ["https://example.com/programme.pdf"])

	def _attach(self, event, file_url, is_private):
		frappe.get_doc(
			{
				"doctype": "File",
				"file_url": file_url,
				"file_name": file_url.rsplit("/", 1)[-1],
				"is_private": is_private,
				"attached_to_doctype": "Event",
				"attached_to_name": event.name,
			}
		).insert(ignore_permissions=True)
