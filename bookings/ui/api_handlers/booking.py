import frappe
from frappe import _
from frappe.query_builder import Order
from frappe.utils import now_datetime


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
