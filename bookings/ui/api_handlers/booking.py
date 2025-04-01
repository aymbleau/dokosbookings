import frappe
from erpnext.venue.doctype.item_booking.item_booking import get_events_for_calendar
from frappe import _
from frappe.desk.calendar import get_resource_ids
from frappe.query_builder import Order
from frappe.utils import get_datetime, get_fullname, now_datetime

from bookings.ui.utils import ui_get_party


@frappe.whitelist(allow_guest=True)
def list_bookings(organization, limit=0):
	if frappe.session.user == "Guest": # Keep to allow non connected users to access the portal
		return []

	if not frappe.db.get_value("Portal User", dict(parenttype="Customer", parentfield="portal_users", parent=organization, user=frappe.session.user)):
		raise frappe.PermissionError

	return _get_bookings(organization, limit=limit)


def _get_bookings(organization, limit=0):
	item_booking = frappe.qb.DocType("Item Booking")
	resource = frappe.qb.DocType("Booking Resource")

	query = (
		frappe.qb.from_(item_booking)
		.left_join(resource)
		.on(item_booking.booking_resource == resource.name)
		.select(item_booking.booking_resource, item_booking.status, item_booking.starts_on, item_booking.ends_on, item_booking.name.as_("id"))
		.select(resource.label, resource.image, resource.group, resource.item_group, resource.route)
		.where((item_booking.user == frappe.session.user) | ((item_booking.party_type == "Customer") & (item_booking.party_name == organization)))
		.where(item_booking.starts_on >= now_datetime())
		.where(item_booking.status.notin(["Cancelled", "In Cart"]))
		.orderby(item_booking.starts_on, order=Order.desc)
	)

	if limit:
		query = query.limit(limit)

	bookings = query.run(as_dict=True)

	# Temporary solution pending translations on client side
	for booking in bookings:
		booking.status = _(booking.status)

	return bookings


@frappe.whitelist(allow_guest=True)
def get_events_for_portal_calendar(start, end):

	events =  get_events_for_calendar(
		start=start,
		end=end,
		doctype="Item Booking",
		field_map={},
		filters={"booking_resource": ("is", "set")},
		fields=["all_day", "booking_resource", "starts_on", "ends_on", "name"]
	)

	return prepared_events(events)


def prepared_events(events):
	customer = ui_get_party()

	for event in events:
		event["start"] = event["starts_on"] if event.get("doctype") != "Subscription" else get_datetime(event["starts_on"]).replace(hour=8)
		event["end"] = event["ends_on"] if event.get("doctype") != "Subscription" else get_datetime(event["ends_on"]).replace(hour=18)
		event["id"] = event["name"]
		event["resourceId"] = event.get("booking_resource")
		event["title"] = "Réservé"
		if (
			("user" in event and event.get("user") == frappe.session.user) or
			("customer" in event and customer and event.get("customer") == customer.name)
		):
			event["backgroundColor"] = "var(--theme-primary)"
			event["title"] = get_fullname(event.get("user")) if event.get("user") else event.get("customer")

		if "color" in event:
			event.pop("color")

	return events

@frappe.whitelist(allow_guest=True)
def get_resources(doctype: str, resource: str, filters: str | None = None):
	return get_resource_ids(doctype=doctype, resource=resource, filters=filters)