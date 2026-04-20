from frappe import _


def get_dashboard_data(data):
	data["non_standard_fieldnames"]["Resource Booking"] = "party_name"
	data["transactions"].append(
		{"label": _("Bookings"), "items": ["Resource Booking"]},
	)

	return data
