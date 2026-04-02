import frappe


def execute():
	if not frappe.db.table_exists("Booking Credit Allocation Rules"):
		return

	frappe.reload_doc("bookings", "doctype", "booking_credit_allocation_rule")

	OldRules = frappe.qb.DocType("Booking Credit Allocation Rules")
	Subscription = frappe.qb.DocType("Subscription")

	rows = (
		frappe.qb.from_(OldRules)
		.join(Subscription)
		.on(OldRules.parent == Subscription.name)
		.select(
			OldRules.booking_credit_type,
			OldRules.quantity,
			OldRules.recurrence,
			OldRules.expiration,
			Subscription.name.as_("subscription"),
			Subscription.customer,
			Subscription.start,
		)
		.where(OldRules.parenttype == "Subscription")
		.run(as_dict=True)
	)

	for row in rows:
		if frappe.db.exists("Booking Credit Allocation Rule", {
			"subscription": row.subscription,
			"booking_credit_type": row.booking_credit_type,
			"recurrence": row.recurrence,
		}):
			continue

		# Insert as draft then set docstatus directly to avoid triggering
		# on_submit → process(), which would query columns not yet synced.
		doc = frappe.get_doc({
			"doctype": "Booking Credit Allocation Rule",
			"subscription": row.subscription,
			"customer": row.customer,
			"booking_credit_type": row.booking_credit_type,
			"quantity": row.quantity,
			"recurrence": row.recurrence,
			"expiration_days": row.expiration,
			"start_date": row.start or frappe.utils.today(),
		})
		doc.insert(ignore_permissions=True)
		doc.db_set("docstatus", 1)
