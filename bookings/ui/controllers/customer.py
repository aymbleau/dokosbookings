import frappe
from frappe import _
from frappe.model import data_fieldtypes

from bookings.ui.types import form_t
from bookings.ui.utils import ui_get_party


@frappe.whitelist()
def get_customer_details():
	customer = ui_get_party()
	return {
		"data": {key: customer.get(key) for key in _get_allowed_fields()},
		"form": _get_form(),
	}


@frappe.whitelist()
def set_customer_details(**data):
	customer = ui_get_party()
	allowed_fields = _get_allowed_fields()
	for key, value in data.items():
		if value is not None and key in allowed_fields:
			customer.set(key, value)
	customer.save()


def _get_allowed_fields():
	return [
		df.get("fieldname")
		for df in _get_form()["fields"]
		if df.get("fieldtype") in data_fieldtypes and df.get("fieldname")
	]


def _get_form() -> form_t:
	return {
		"fields": [
			{
				"fieldname": "customer_name",
				"fieldtype": "Data",
				"required": True,
				"label": _("Customer Name"),
			},
			{
				"fieldname": "tax_id",
				"fieldtype": "Data",
				"required": False,
				"label": _("Tax ID"),
			},
		],
		"buttons": {
			"save": _("Save"),
			"reset": _("Cancel"),
		},
		"endpoints": {
			"save": "bookings.ui.api.set_customer_details",
		},
	}
