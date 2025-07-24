import frappe
from frappe.utils.data import squoted
from frappe.utils.nestedset import get_descendants_of
from webshop.webshop.shopping_cart.cart import get_party


def should_redirect_for_customer():
	"""Check if redirection should be applied based on customer group"""
	if frappe.session.user == "Guest":
		return True  # Default behavior for guests

	customer = get_party()
	if not customer:
		return True

	# Get the customer group setting for redirection
	target_customer_group = frappe.db.get_single_value("Booking Settings", "redirect_customer_group")
	if not target_customer_group:
		return True  # If no specific group is set, apply to all customers

	current_customer_group = customer.customer_group
	# Check if current customer group matches the target group
	# Handle nested customer groups

	allowed_groups = get_descendants_of("Customer Group", target_customer_group)
	allowed_groups.append(target_customer_group)
	return current_customer_group in allowed_groups


def update_website_context(context):
	if not frappe.db.get_single_value("Booking Settings", "redirect_old_pages_to_new_portal"):
		return

	if not should_redirect_for_customer():
		return

	if frappe.request:
		path = frappe.request.path
		if path.startswith("/me"):
			frappe.local.response["type"] = "redirect"
			frappe.local.response["location"] = "/bookings-ui/account"
			raise frappe.Redirect

		elif path.startswith("/order"):
			frappe.local.response["type"] = "redirect"
			frappe.local.response["location"] = "/bookings-ui/orders"
			raise frappe.Redirect

	if context.get("controller") == "webshop.webshop.doctype.website_item.website_item":
		if doc := context.get("doc"):
			if frappe.db.exists("Booking Resource", {"route": doc.route}):
				frappe.redirect(f"/bookings-ui/resource/{squoted(doc.route)}")

	if context.get("controller") == "frappe.website.doctype.web_form.web_form":
		if context.get("name") == "booking-contract":
			if doc := context.get("reference_doc"):
				if name := doc.get("name"):
					frappe.redirect(f"/bookings-ui/contract/{squoted(name)}")

	if context.get("controller") == "frappe.desk.doctype.event.event":
		if context.get("doctype") == "Event":
			if name := context.get("name"):
				frappe.redirect(f"/bookings-ui/event/{squoted(name)}")

	# from bookings.ui.utils import pick
	# print(pick(context, {"basepath", "basename", "name", "path", "route", "controller", "base_template_path", "template", "doctype"}))
