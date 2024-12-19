import frappe


@frappe.whitelist(allow_guest=True)
def get_my_customers():
	if frappe.session.user == "Guest":
		return []
	customers: list[str] = frappe.get_all(
		"Portal User",
		{
			"parenttype": "Customer",
			"parentfield": "portal_users",
			"user": frappe.session.user,
		},
		pluck="parent",
	)
	return frappe.get_all(
		"Customer",
		{
			"name": ("in", set(customers)),
		},
		["name", "customer_name"],
	)
