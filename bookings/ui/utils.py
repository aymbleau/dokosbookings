from typing import TYPE_CHECKING

import frappe
from webshop.webshop.shopping_cart.cart import _get_cart_quotation, get_party

if TYPE_CHECKING:
	from erpnext.selling.doctype.customer.customer import Customer


def ui_get_party(customer: str | None = None) -> "Customer":
	selected_customer_name = customer or frappe.get_request_header("X-Bookings-Customer", "")

	if selected_customer_name:
		has_portal_access = frappe.db.exists(
			"Portal User",
			{
				"parent": selected_customer_name,
				"parenttype": "Customer",
				"user": frappe.session.user,
			},
		)
		if has_portal_access:
			return frappe.get_cached_doc("Customer", selected_customer_name)  # type: ignore

	return get_party()  # type: ignore


def ui_get_cart(customer: str | None = None):
	cart = _get_cart_quotation(party=ui_get_party(customer))
	return cart
