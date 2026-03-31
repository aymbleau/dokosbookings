import frappe


def execute():
	"""Fix portal-invited users whose Contact is missing the dynamic link to their Customer.

	Before this patch, BookingsPortalPermission.after_insert only added the user to
	Customer.portal_users but did not create/link a Contact, breaking get_linked_customers()
	and therefore resource booking confirmation (dokos/bookings#163).
	"""
	from bookings.bookings.doctype.bookings_portal_permission.bookings_portal_permission import (
		_get_or_create_contact,
		_has_dynamic_link,
	)

	permissions = frappe.get_all(
		"Bookings Portal Permission",
		filters={"reference_doctype": "Customer"},
		fields=["user", "reference_name"],
	)

	# Cache contacts by user to avoid repeated DB lookups when a user
	# has BPP records for multiple Customers.
	contact_cache: dict[str, "frappe.contacts.doctype.contact.contact.Contact"] = {}

	for perm in permissions:
		if perm.user not in contact_cache:
			if not frappe.db.exists("User", perm.user):
				continue
			contact_cache[perm.user] = _get_or_create_contact(perm.user)

		contact = contact_cache[perm.user]
		if not _has_dynamic_link(contact, "Customer", perm.reference_name):
			contact.append("links", {"link_doctype": "Customer", "link_name": perm.reference_name})
			contact.save(ignore_permissions=True)
