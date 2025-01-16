import frappe
from frappe.utils.data import squoted


def update_website_context(context):
	# print(context.keys())  # basepath, basename, name, path, route, controller, base_template_path, template, doctype

	if context.get("controller") == "webshop.webshop.doctype.website_item.website_item":
		if doc := context.get("doc"):
			if frappe.db.exists("Booking Resource", {"route": doc.route}):
				frappe.redirect(f"/bookings-ui/resource/{squoted(doc.route)}")
