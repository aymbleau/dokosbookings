import frappe


def execute():
	"""Link Resource Bookings migrated from v4 to their Booking Resource.

	`Resource Booking.booking_resource` is mandatory in v5, but it is only ever written by
	the `set_link_to_resource` validate hook. Rows migrated from v4 `Item Booking` are never
	re-saved, so they come out of the upgrade with the field empty. Three things break:

	- `check_overlaps()` returns early when the field is unset, so overlap protection is
	  silently disabled for every migrated booking and a new one can be created on top of it;
	- the desk Planning view keys events on `booking_resource`, so they render nowhere;
	- `get_events_for_portal_calendar()` filters on `booking_resource is set`, so the
	  `/bookings-ui` planning grid shows every occupied slot as free.

	Resolve the link the same way the hook does, from the `item` the v4 row still carries.
	"""
	if not (
		frappe.db.has_column("Resource Booking", "booking_resource")
		and frappe.db.has_column("Resource Booking", "item")
	):
		return

	# `creation asc` makes the pick deterministic when several resources share one Item;
	# the validate hook takes an arbitrary match, which is what we are reproducing here.
	resources = frappe.get_all(
		"Booking Resource",
		filters={"item": ("is", "set")},
		fields=["name", "item"],
		order_by="creation asc",
	)
	if not resources:
		return

	by_item = {}
	shared_items = set()
	for resource in resources:
		if resource.item in by_item:
			shared_items.add(resource.item)
			continue
		by_item[resource.item] = resource.name

	booking = frappe.qb.DocType("Resource Booking")
	is_unlinked = booking.booking_resource.isnull() | (booking.booking_resource == "")

	for item, resource in by_item.items():
		frappe.qb.update(booking).set(booking.booking_resource, resource).where(
			is_unlinked & (booking.item == item)
		).run()

	if shared_items:
		frappe.log_error(
			title="backfill_booking_resource: several resources share one Item",
			message=(
				"These Items are linked to more than one Booking Resource, so the oldest one was "
				f"used for their existing bookings: {sorted(shared_items)}"
			),
		)

	unresolved = frappe.db.count("Resource Booking", {"booking_resource": ("is", "not set")})
	if unresolved:
		frappe.log_error(
			title="backfill_booking_resource: bookings left unlinked",
			message=(
				f"{unresolved} Resource Booking(s) still have no Booking Resource, because their "
				"Item has none. Overlap checks stay disabled for those rows until a resource "
				"exists for the Item and this patch is re-run."
			),
		)
