from frappe import _


def get_dashboard_data(data):
	data["non_standard_fieldnames"]["Item Booking"] = "item"
	data["non_standard_fieldnames"]["Item Booking Calendar"] = ["item"]
	data["transactions"].append(
		{"label": _("Bookings"), "items": ["Item Booking", "Item Booking Calendar"]},
	)

	return data
