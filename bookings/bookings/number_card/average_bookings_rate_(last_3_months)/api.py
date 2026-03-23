import frappe

from bookings.bookings.report.resource_booking_rate.resource_booking_rate import get_data as get_report_data


@frappe.whitelist()
def get_data(*args, **kwargs):

	str_filters = frappe.parse_json(kwargs).get("filters", {})

	filters = frappe._dict(frappe.parse_json(str_filters))

	if not (data := get_report_data(filters)):
		return 0.0

	total = sum(d.get("total", 0.0) for d in data[0])
	capacity = sum(d.get("capacity", 0.0) for d in data[0])

	return {
		"value": (total / capacity if capacity else 1.0) * 100.0,
		"fieldtype": "Percent",
		"route": ["query-report", "Resource Booking Rate"],
	}
