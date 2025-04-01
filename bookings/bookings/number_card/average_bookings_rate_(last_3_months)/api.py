import frappe


@frappe.whitelist()
def get_data(*args, **kwargs):
	print(args)
	print(kwargs)