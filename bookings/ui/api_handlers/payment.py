from typing import Literal
from urllib.parse import urlencode

import frappe

from bookings.ui.api_handlers.list import get_list
from bookings.ui.utils import ui_get_party


@frappe.whitelist()
def get_payment_url(doctype: Literal["Sales Invoice", "Sales Order", "Quotation"], name: str):
	docs = get_list(doctype, filters={"name": name})
	if len(docs) != 1 or docs[0]["name"] != name:
		raise frappe.DoesNotExistError

	# shopping_cart_settings = get_shopping_cart_settings()
	doc = frappe.get_cached_doc(doctype, name)

	if not doc.docstatus == 1:
		raise frappe.DoesNotExistError

	params = {
		"dt": doctype,
		"dn": name,
		"submit_doc": 1,
		"order_type": "Shopping Cart",
	}
	return f"/api/method/erpnext.accounts.doctype.payment_request.payment_request.get_or_make_payment_request?{urlencode(params)}"


@frappe.whitelist()
def list_payment_methods():
	out = []
	for ref in ui_get_party().payment_gateways_references:
		out.append({"payment_method": ref.payment_method, "id": ref.name})
	return out


@frappe.whitelist()
def delete_payment_method(id: str):
	customer = ui_get_party()
	for ref in customer.payment_gateways_references:
		if ref.name == id:
			customer.remove(ref)
			break
	customer.save(ignore_permissions=True)
