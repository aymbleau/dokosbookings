from frappe import _


def get_dashboard_data(data):
	data["non_standard_fieldnames"]["Resource Booking"] = "item"
	data["non_standard_fieldnames"]["Resource Booking Calendar"] = "item"
	data["transactions"].append(
		{"label": _("Bookings"), "items": ["Resource Booking", "Resource Booking Calendar"]},
	)

	return data
