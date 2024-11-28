from typing import Literal
from urllib.parse import urlencode

import frappe

from bookings.ui.controllers.list import get_list


@frappe.whitelist(allow_guest=False, methods=["POST"])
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

	# from erpnext.accounts.doctype.payment_request.payment_request import make_payment_request
	# from frappe.utils.data import flt
	# from webshop.webshop.doctype.webshop_settings.webshop_settings import get_shopping_cart_settings
	# if (
	# 	shopping_cart_settings.authorized_modes_of_payment
	# 	and not shopping_cart_settings.no_payment_gateway
	# 	and (flt(doc.rounded_total or doc.grand_total) - flt(doc.get("advance_paid", 0))) > 0.0
	# ):
	# 	pr = make_payment_request(
	# 		dn=doc.name,
	# 		dt=doc.doctype,
	# 		submit_doc=1,
	# 		order_type="Shopping Cart",
	# 		return_doc=1,
	# 	)
	# 	return pr.payment_url
	# frappe.throw("Invalid document")
