import frappe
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


def grant_initial_portal_users(doc, method=None):
	"""Give Owner rights to the portal users a customer is created with.

	This covers customers created for a user at signup or first cart, whatever app
	creates them. Users added later need an explicit Bookings Portal Permission.
	"""
	from bookings.bookings.doctype.bookings_portal_permission.bookings_portal_permission import (
		grant_owner_permission,
	)

	for row in doc.get("portal_users") or []:
		if row.user and frappe.db.exists("User", row.user):
			grant_owner_permission(row.user, doc.name)
