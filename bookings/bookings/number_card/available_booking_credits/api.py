import frappe

from bookings.bookings.report.booking_credits_balance.booking_credits_balance import (
	get_data as get_report_data,
)


@frappe.whitelist()
def get_data(*args, **kwargs):
	filters = frappe._dict()
	if not (data := get_report_data(filters)):
		return 0.0

	return {
		"value": sum(d.get("balance", 0.0) for d in data),
		"fieldtype": "Int",
		"route": ["query-report", "Booking Credits Balance"],
	}
