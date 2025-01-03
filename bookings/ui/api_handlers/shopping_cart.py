import frappe
import frappe.permissions

from bookings.ui.utils import ui_get_cart


@frappe.whitelist(allow_guest=True)
def get_cart():
	return ui_get_cart()
