import frappe
from frappe.utils import now_datetime, sbool

from bookings.bookings.shopping_cart.cart import get_cart_quotation, render_quotation


def override_cart_quotation_context(context):
	if not (
		acceptance_checkboxes := [
			custom_cart_block
			for custom_cart_block in context.cart_settings.custom_cart_blocks
			if custom_cart_block.web_template == "Acceptance Checkbox"
		]
	):
		return

	default_print_format = frappe.db.get_value(
		"Property Setter",
		dict(property="default_print_format", doc_type="Quotation"),
		"value",
	)
	if default_print_format:
		context.doc.print_format = default_print_format
	else:
		context.doc.print_format = "Standard"

	if not context.doc.booking_contract_accepted_user:
		checkbox_on_cart = any(checkbox.show_on_cart for checkbox in acceptance_checkboxes)
		if context.allow_checkout_with_shipping:
			context.allow_checkout_with_shipping = not checkbox_on_cart

		if context.allow_checkout_without_shipping:
			context.allow_checkout_without_shipping = not checkbox_on_cart

		if context.allow_placing_order:
			checkbox_on_checkout = any(checkbox.show_on_checkout for checkbox in acceptance_checkboxes)
			context.allow_placing_order = not checkbox_on_checkout


@frappe.whitelist()
def accept_contract(quotation, accepted=False):
	doc = frappe.get_doc("Quotation", quotation)

	if sbool(accepted):
		doc.db_set("booking_contract_accepted_datetime", now_datetime())
		doc.db_set("booking_contract_accepted_user", frappe.session.user)

	else:
		doc.db_set("booking_contract_accepted_datetime", None)
		doc.db_set("booking_contract_accepted_user", None)

	doc.reload()

	context = get_cart_quotation(doc)

	if context.allow_checkout_with_shipping:
		context.allow_checkout_with_shipping = sbool(accepted)

	if context.allow_checkout_without_shipping:
		context.allow_checkout_without_shipping = sbool(accepted)

	return render_quotation(context)
