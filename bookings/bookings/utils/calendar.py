import frappe
from pypika.functions import Coalesce


def get_resource_booking_calendar(resource: str | None = None, uom: str | None = None):
	# Find Booking Resource for the item
	if resource and uom:
		BR = frappe.qb.DocType("Booking Resource")
		BRP = frappe.qb.DocType("Booking Resource Pricing")

		# Grab the first matching Resource Price, filtered by UOM.

		query = (
			frappe.qb.from_(BR)
			.left_join(BRP)
			.on((BR.name == BRP.parent) & (BRP.parenttype == "Booking Resource") & (BRP.uom == uom))
			.select(BRP.calendar)
			.where(BR.name == resource)
			.limit(1)
		)

		res = query.run()
		res = res and res[0] and res[0][0]
		if res:
			return res

