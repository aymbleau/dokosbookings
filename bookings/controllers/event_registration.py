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
