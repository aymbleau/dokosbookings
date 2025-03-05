import frappe
from frappe.utils.data import squoted


def update_website_context(context):

	if not frappe.db.get_single_value("Booking Settings", "redirect_old_pages_to_new_portal"):
		return

	if frappe.request:
		path = frappe.request.path
		if path.startswith("/me"):
			frappe.local.response['type'] = 'redirect'
			frappe.local.response['location'] = "/bookings-ui/account"
			raise frappe.Redirect

		elif path.startswith("/order"):
			frappe.local.response['type'] = 'redirect'
			frappe.local.response['location'] = "/bookings-ui/orders"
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
