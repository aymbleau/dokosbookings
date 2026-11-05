import frappe
from frappe import _
from webshop.webshop.doctype.webshop_settings.webshop_settings import get_shopping_cart_settings

from bookings.bookings.doctype.booking_contract.booking_contract import BookingContract
from bookings.ui.api_handlers.list import get_list


@frappe.whitelist(allow_guest=True)
def sign_contract(name: str):
	doc: "BookingContract" = frappe.get_doc("Booking Contract", name)  # type: ignore
	if not doc.has_webform_permission():
		frappe.throw(_("You are not permitted to sign this contract"), frappe.PermissionError)

	if doc.status not in ("Pending", "Pending Signature"):
		frappe.throw(_("This contract is not pending signature"), frappe.ValidationError)

	doc.validate_contract()
	# doc.run_method("on_webform_save")

	if sales_order := frappe.db.get_value(
		"Sales Order", dict(docstatus=1, booking_contract=doc.amended_contract or doc.name)
	):
		so = frappe.get_cached_doc("Sales Order", sales_order)  # type: ignore
		if redirect := so.run_method(
			"get_redirect_url",
			get_shopping_cart_settings(),
			payment_link=True,
		):
			return {"redirect": redirect}


@frappe.whitelist(allow_guest=True)
def get_contract(name: str):
	res = get_list("Booking Contract", filters={"name": name})

	if res:
		return res[0]

	raise frappe.DoesNotExistError


@frappe.whitelist(allow_guest=True)
def get_minimum_termination_date(name: str):
	res = get_list("Booking Contract", filters={"name": name})

	if res:
		return frappe.get_doc("Booking Contract", res[0]["name"]).get_minimum_termination_date()

	raise frappe.DoesNotExistError
