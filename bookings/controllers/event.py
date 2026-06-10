from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from frappe.desk.doctype.event.event import Event


def on_event_update(doc: "Event", *args, **kwargs):
	# Event registration items are added to the cart by item code directly; no Website Item
	# is required anymore (the bookings cart resolves display data from the Item).
	pass
