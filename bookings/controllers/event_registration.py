from typing import TYPE_CHECKING

import frappe

if TYPE_CHECKING:
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice
	from erpnext.selling.doctype.quotation.quotation import Quotation
	from erpnext.selling.doctype.sales_order.sales_order import SalesOrder


def on_transaction_submit(doc: "Quotation | SalesOrder | SalesInvoice", *args, **kwargs):
	event_registrations_to_submit = set()
	for row in doc.get("items", {"event_registration": ("is", "set")}):
		if name := row.event_registration:
			event_registrations_to_submit.add(name)
	if event_registrations_to_submit:
		event_registrations_to_submit = frappe.get_all(
			"Event Registration",
			{"docstatus": 0, "name": ("in", event_registrations_to_submit)},
			pluck="name",
			order_by="name",
		)
		for name in event_registrations_to_submit:
			er = frappe.get_doc("Event Registration", name)
			er.flags.ignore_permissions = True
			er.submit()


def add_event_field_to_registration_form(web_form, *args, **kwargs):
	"""Web forms only save the fields they list, so a registration form without
	an `event` field silently drops the event it is opened for."""
	if web_form.doc_type != "Event Registration":
		return
	if any(df.fieldname == "event" for df in web_form.web_form_fields):
		return

	web_form.append(
		"web_form_fields",
		{
			"fieldname": "event",
			"fieldtype": "Link",
			"options": "Event",
			"label": "Event",
			# Not `reqd`: Web Form refuses hidden mandatory rows, and the DocType already requires `event`
			"hidden": 1,
			"read_only": 1,
		},
	)


def on_cart_item_update(quotation, quotation_items, request_args):
	er_name = request_args.get("event_registration")
	if not er_name:
		return

	item_code = request_args.get("item_code")

	last_registration_item_row = None
	for item in quotation.get("items"):
		if item.get("event_registration") == er_name:
			return  # Nothing to do
		elif not item.get("event_registration") and item.get("item_code") == item_code:
			last_registration_item_row = item

	if last_registration_item_row:
		# The event registration was not registered in the cart item row, do it now
		last_registration_item_row.event_registration = er_name


def on_cart_item_removal(quotation, quotation_items, request_args):
	kept = set(it.name for it in quotation_items)
	prev = quotation.get("items", {"event_registration": ("!=", None)})
	for it in prev:
		if it.name not in kept:
			frappe.delete_doc(
				"Event Registration", it.event_registration, ignore_permissions=True, force=True
			)
