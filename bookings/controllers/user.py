from frappe import _

def get_dashboard_data(data):
	data["transactions"].extend(
		[
			{"label": _("Badges"), "items": ["Booking Badge"]},
		]
	)

	return data