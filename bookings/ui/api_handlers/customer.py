import frappe
from frappe import _
from frappe.contacts.doctype.address.address import Address
from frappe.model import data_fieldtypes
from frappe.model.document import Document

from bookings.ui.types import form_t, option_t
from bookings.ui.utils import ui_get_party, ui_translate_options


@frappe.whitelist(allow_guest=True)
def get_customers():
	if frappe.session.user == "Guest":
		return []
	return frappe.get_all(
		"Portal User",
		{
			"parenttype": "Customer",
			"parentfield": "portal_users",
			"user": frappe.session.user,
		},
		pluck="parent",
	)


@frappe.whitelist()
def get_customer_details():
	customer = ui_get_party()
	return {
		"data": {key: _get_value(customer, key) for key in _get_allowed_fields() if key},
		"form": _get_form(),
	}


@frappe.whitelist()
def set_customer_details(**data):
	customer = ui_get_party()
	allowed_fields = _get_allowed_fields()

	customer_updates = {}
	address_updates = {}

	for key, value in data.items():
		if value is None or key not in allowed_fields:
			continue

		if key.startswith("customer_primary_address."):
			key = key.split(".")[1]
			address_updates[key] = value
		else:
			customer_updates[key] = value

	customer_primary_address: "Address"
	if customer.customer_primary_address:
		customer_primary_address = frappe.get_doc("Address", customer.customer_primary_address)  # type: ignore
	else:
		customer_primary_address = frappe.new_doc("Address")  # type: ignore
		customer_primary_address.append(
			"links",
			{
				"link_doctype": customer.doctype,
				"link_name": customer.name,
			},
		)
	if not customer_primary_address.address_title:
		address_updates["address_title"] = customer.name
	customer_primary_address.update(address_updates)
	customer_primary_address.save(ignore_permissions=True)

	customer_updates["customer_primary_address"] = customer_primary_address.name

	customer.reload()
	customer.update(customer_updates)
	customer.save(ignore_permissions=True)


def _get_value(doc: Document, key: str) -> str | int | float | None:
	if "." in key:
		linkname, subkey = key.split(".", maxsplit=1)
		dt = doc.meta.get_options(linkname)
		dn = _get_value(doc, linkname)
		if not dn:
			return None
		return _get_value(frappe.get_cached_doc(dt, dn), subkey)
	else:
		return doc.get(key)  # type: ignore


def _get_allowed_fields():
	return [
		df.get("fieldname")
		for df in _get_form()["fields"]
		if df.get("fieldtype") in data_fieldtypes and df.get("fieldname")
	]


def _get_form() -> form_t:
	all_countries: list[option_t] = frappe.get_all(
		"Country", fields=["name as value", "country_name as label"]
	)
	return {
		"fields": [
			{
				"fieldtype": "Section Break",
				"label": "Identité de la structure",
			},
			{
				"fieldname": "customer_name",
				"fieldtype": "Data",
				"label": _("Nom complet"),
				"required": True,
				"autocomplete": "organization",
			},
			{
				"fieldname": "tax_id",
				"fieldtype": "Data",
				"label": _("Tax ID"),
				"autocomplete": "organization",
			},
			{
				"fieldtype": "Section Break",
				"label": "Adresse de facturation",
			},
			{
				"fieldname": "customer_primary_address.address_line1",
				"fieldtype": "Data",
				"label": _("Address Line 1"),
				"required": True,
				"autocomplete": "address-line1",
			},
			{
				"fieldtype": "Section Break",
			},
			{
				"fieldname": "customer_primary_address.address_line2",
				"fieldtype": "Data",
				"label": _("Address Line 2"),
				"autocomplete": "address-line2",
			},
			{
				"fieldtype": "Section Break",
			},
			{
				"fieldname": "customer_primary_address.pincode",
				"fieldtype": "Data",
				"label": _("Pincode"),
				"required": True,
				"autocomplete": "postal-code",
			},
			{
				"fieldname": "customer_primary_address.city",
				"fieldtype": "Data",
				"label": _("City"),
				"required": True,
				"autocomplete": "address-level2",
			},
			{
				"fieldtype": "Section Break",
			},
			{
				"fieldname": "customer_primary_address.country",
				"fieldtype": "Select",
				"label": _("Country"),
				"required": True,
				"default": "France",
				"options": ui_translate_options(all_countries, "Country"),
				"autocomplete": "country-name",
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
