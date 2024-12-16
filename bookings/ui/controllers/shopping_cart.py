import frappe
import frappe.permissions
from webshop.webshop.doctype.webshop_settings.webshop_settings import (
	get_shopping_cart_settings as _get_shopping_cart_settings,
)

from bookings.ui.utils import ui_get_cart


@frappe.whitelist(allow_guest=True)
def get_cart(customer: str | None = None):
	return ui_get_cart(customer)


@frappe.whitelist(allow_guest=True)
def get_cart_settings(customer: str | None = None):
	return _get_shopping_cart_settings()
