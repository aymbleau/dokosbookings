import frappe


def get_availability(resource: str | None = None, uom: str | None = None):
	if resource:
		BR = frappe.qb.DocType("Booking Resource")
		BRP = frappe.qb.DocType("Booking Resource Pricing")

		join_condition = (BR.name == BRP.parent) & (BRP.parenttype == "Booking Resource")
		if uom:
			join_condition = join_condition & (BRP.uom == uom)

		query = (
			frappe.qb.from_(BR)
			.left_join(BRP)
			.on(join_condition)
			.select(BRP.availability)
			.where(BR.name == resource)
			.limit(1)
		)

		res = query.run()
		res = res and res[0] and res[0][0]
		if res:
			return res
