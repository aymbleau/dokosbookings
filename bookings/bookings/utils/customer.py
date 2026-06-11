import frappe


def get_linked_customers(user):
	contact = frappe.qb.DocType("Contact")
	dynamic_link = frappe.qb.DocType("Dynamic Link")

	contacts = (
		frappe.qb.from_(contact)
		.join(dynamic_link)
		.on(contact.name == dynamic_link.parent)
		.select(dynamic_link.link_name, dynamic_link.link_doctype)
		.where(contact.user == user)
		.run(as_dict=1)
	)

	return [c.link_name for c in contacts if c.link_doctype == "Customer"], [
		c.link_name for c in contacts if c.link_doctype == "Lead"
	]


@frappe.whitelist()
def get_customer(user=None):
	if not user:
		user = frappe.session.user

	try:
		from bookings.bookings.shopping_cart.cart import get_party

		if party := get_party(user=user):
			return party.name
	except ImportError:
		pass

	customers, dummy = get_linked_customers(user)
	return customers[0] if customers else ""
