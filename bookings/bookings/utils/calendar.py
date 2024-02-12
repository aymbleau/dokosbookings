import frappe
from pypika.functions import Coalesce


def get_item_booking_calendar(item: str | None = None, uom: str | None = None):
	# Find Booking Resource for the item
	if item and uom:
		BR = frappe.qb.DocType("Booking Resource")
		BRP = frappe.qb.DocType("Booking Resource Pricing")

		# Grab the first matching Resource Price, filtered by UOM.
		# Else, grab the first default_calendar or the Resource.

		query = (
			frappe.qb.from_(BR)
			.left_join(BRP)
			.on((BR.name == BRP.parent) & (BRP.parenttype == "Booking Resource") & (BRP.uom == uom))
			.select(Coalesce(BRP.calendar, BR.default_calendar).as_("calendar"))
			.where(BR.item == item)
			.limit(1)
		)

		res = query.run()
		res = res and res[0] and res[0][0]
		if res:
			return res

		# resource = frappe.db.get_value(
		# 	"Booking Resource", {"item": item}, ["name", "default_calendar"], as_dict=True
		# )
		# if resource and resource.default_calendar:
		# 	return resource.default_calendar
