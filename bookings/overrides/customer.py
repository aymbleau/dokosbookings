from frappe import _


def get_dashboard_data(data):
	# Resource bookings and the recurring booking contract both link to the customer;
	# surface them together on the customer's Connections tab.
	data["non_standard_fieldnames"]["Resource Booking"] = "party_name"
	data["transactions"].append(
		{"label": _("Bookings"), "items": ["Resource Booking", "Booking Contract"]},
	)

	# Hide the generic CRM "Contract" for booking customers: it duplicates the booking
	# contract and only adds confusion. Drop it from its group and its field mapping.
	for group in data["transactions"]:
		if "Contract" in group["items"]:
			group["items"].remove("Contract")
	data["non_standard_fieldnames"].pop("Contract", None)

	return data
