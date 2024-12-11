import frappe
from frappe import _
from frappe.model import data_fieldtypes

from bookings.ui.types import form_t


@frappe.whitelist()
def get_contact_details():
	user = frappe.get_cached_doc("User", frappe.session.user)
	return {
		"data": {key: user.get(key) for key in _get_allowed_fields()},
		"form": _get_form(),
	}


@frappe.whitelist()
def set_contact_details(**data):
	user = frappe.get_cached_doc("User", frappe.session.user)
	allowed_fields = _get_allowed_fields()
	for key, value in data.items():
		if value is not None and key in allowed_fields:
			user.set(key, value)
	user.save()


def _get_allowed_fields():
	return [
		df.get("fieldname")
		for df in _get_form()["fields"]
		if df.get("fieldtype") in data_fieldtypes and df.get("fieldname")
	]
	# wf: WebForm = frappe.get_cached_doc("Web Form", "edit-profile")  # type: ignore
	# allowed_fields = {str(df.fieldname): df for df in wf.web_form_fields if df.fieldtype in data_fieldtypes}
	# return allowed_fields


def _get_form() -> form_t:
	return {
		"fields": [
			{
				"fieldname": "first_name",
				"fieldtype": "Data",
				"required": True,
				"label": _("First Name"),
				"autocomplete": "given-name",
			},
			{
				"fieldname": "last_name",
				"fieldtype": "Data",
				"label": _("Last Name"),
				"autocomplete": "family-name",
			},
			{
				"fieldname": "birth_date",
				"fieldtype": "Date",
				"label": _("Birth Date"),
				"autocomplete": "bday",
			},
			{
				"fieldtype": "Section Break",
				"label": _("Contact"),
			},
			{
				"fieldname": "website",
				"fieldtype": "Data",
				"label": _("Website"),
			},
			{
				"fieldname": "phone",
				"fieldtype": "Data",
				"label": _("Phone"),
			},
			{
				"fieldname": "mobile_no",
				"fieldtype": "Data",
				"label": _("Mobile No"),
			},
			{
				"fieldtype": "Section Break",
				"label": _("About"),
			},
			{
				"fieldname": "interest",
				"fieldtype": "Text",
				"label": _("Interests"),
			},
			{
				"fieldname": "bio",
				"fieldtype": "Text",
				"label": _("Bio"),
			},
		],
		"buttons": {
			"save": _("Save"),
			"reset": _("Cancel"),
		},
		"endpoints": {
			"save": "bookings.ui.api.set_contact_details",
		},
	}
