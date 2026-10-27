import frappe

from bookings.bookings.doctype.bookings_portal_permission.bookings_portal_permission import (
	PERMISSION_FIELDS,
)

PARTY_DOCTYPES = ("Customer", "Supplier")


def execute():
	"""Give full org rights to each portal user that has no Bookings Portal Permission.

	Org rights are now fail-closed (dokos/bookings#180). Before, a portal user without a
	permission doc had all rights. This keeps that access for existing members.
	"""
	existing = {
		(row.reference_doctype, row.reference_name, row.user)
		for row in frappe.get_all(
			"Bookings Portal Permission",
			filters={"reference_doctype": ("in", PARTY_DOCTYPES)},
			fields=["reference_doctype", "reference_name", "user"],
		)
	}
	users = set(frappe.get_all("User", pluck="name"))

	portal_users = frappe.get_all(
		"Portal User",
		filters={"parenttype": ("in", PARTY_DOCTYPES), "parentfield": "portal_users"},
		fields=["parenttype", "parent", "user"],
		order_by="parent asc, idx asc",
	)
	for row in portal_users:
		key = (row.parenttype, row.parent, row.user)
		if key in existing or row.user not in users:
			continue
		existing.add(key)
		_insert_permission(*key)


def _insert_permission(party_doctype: str, party: str, user: str):
	# db_insert skips after_insert: the user is already a portal user.
	doc = frappe.new_doc("Bookings Portal Permission")
	doc.update({"reference_doctype": party_doctype, "reference_name": party, "user": user})
	for fieldname in PERMISSION_FIELDS:
		doc.set(fieldname, 1)
	doc.db_insert()
