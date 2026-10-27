from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

import frappe

from bookings.bookings.doctype.bookings_portal_permission.bookings_portal_permission import (
	PERMISSION_FIELDS,
	BookingsPortalPermission,
)
from bookings.ui.utils import ui_get_party

if TYPE_CHECKING:
	from frappe.core.doctype.docfield.docfield import DocField


@dataclass
class perm_spec_t:
	fieldname: str

	@property
	def label(self):
		return frappe._(self.df.label or self.df.fieldname or "", context=self.df.parent)

	@property
	def df(self) -> "DocField":
		return frappe.get_meta("Bookings Portal Permission").get_field(self.fieldname)  # type: ignore

	def to_json(self):
		return {"fieldname": self.fieldname, "label": self.label}


def _get_permission_specs():
	return [perm_spec_t(fieldname) for fieldname in PERMISSION_FIELDS]


def bookings_only_with_org_permission(perm: str):
	if not bookings_has_org_permission(perm):
		frappe.throw("unauthorized: contact your organization admin to request more permissions")


def bookings_has_org_permission(perm: str) -> bool:
	# Fail closed: a portal user without a permission doc has no org rights.
	doc = _get(str(frappe.session.user))
	return bool(doc and doc.get(perm))


@frappe.whitelist(allow_guest=True)
def list_permission_specs():
	return [s.to_json() for s in _get_permission_specs()]


@frappe.whitelist(allow_guest=True)
def list_org_members():
	bookings_only_with_org_permission("p_manage_members")
	return _list_org_members()


def _list_org_members(filters=None) -> list[dict]:
	customer = ui_get_party()
	if not customer:
		return []

	filters = filters or {}
	members = defaultdict(dict)

	for row in customer.get("portal_users", filters=filters):
		u: str = row.user  # type: ignore
		members[u]["user"] = u
		members[u]["added_on"] = row.creation
		for s in _get_permission_specs():
			members[u][s.fieldname] = False

	fields = {s.fieldname for s in _get_permission_specs()}
	fields.add("user")
	bpps = frappe.get_all(
		"Bookings Portal Permission",
		filters={"reference_doctype": customer.doctype, "reference_name": customer.name, **filters},
		fields=list(fields),
	)
	for bpp in bpps:
		u: str = bpp.user  # type: ignore
		members[u]["user"] = u
		for s in _get_permission_specs():
			members[u][s.fieldname] = bool(bpp[s.fieldname])

	return sorted(members.values(), key=lambda x: x.get("user"))  # type: ignore


@frappe.whitelist()
def upsert_org_members(updates: dict[str, dict[str, bool]]):
	bookings_only_with_org_permission("p_manage_members")

	customer = ui_get_party()
	if not customer:
		return frappe.throw("no customer selected")

	for user, perms in updates.items():
		doc: "BookingsPortalPermission | None" = _get(user)

		if perms.get("REMOVED"):
			_remove_member(doc or _new_permission(user, customer, rights=False))
			continue

		if not doc:
			# An invitation without explicit rights keeps the historic full-rights default.
			# A listed member without a doc starts from no rights, as the list shows.
			doc = _new_permission(user, customer, rights=bool(perms.get("ADDED")))

		if perms.get("ADDED"):
			doc.user = _create_user_if_needed(user)

		for s in _get_permission_specs():
			p = perms.get(s.fieldname)
			if p is not None:
				doc.set(s.fieldname, p)
		doc.save(ignore_permissions=True)


@frappe.whitelist()
def get_my_permissions():
	u: str = frappe.session.user  # type: ignore
	if members := _list_org_members({"user": u}):
		return members[0]


def _get(user: str) -> "BookingsPortalPermission | None":
	customer = ui_get_party()
	if not customer:
		return None

	if dn := frappe.db.exists(
		"Bookings Portal Permission",
		{"user": user, "reference_doctype": customer.doctype, "reference_name": customer.name},
	):
		return frappe.get_doc("Bookings Portal Permission", dn)  # type: ignore


def _new_permission(user: str, customer, rights: bool) -> "BookingsPortalPermission":
	doc: "BookingsPortalPermission" = frappe.new_doc("Bookings Portal Permission")  # type: ignore
	doc.user = user
	doc.reference_doctype = customer.doctype
	doc.reference_name = str(customer.name)
	for s in _get_permission_specs():
		doc.set(s.fieldname, rights)
	return doc


def _remove_member(doc: "BookingsPortalPermission"):
	doc.remove_from_portal_users()
	if not doc.is_new():
		doc.delete(ignore_permissions=True)


def _create_user_if_needed(email_address: str):
	if name := frappe.db.exists("User", {"email": email_address}):
		return name  # No need to create the user

	if not email_address or not isinstance(email_address, str):
		frappe.throw(frappe._("{0} is not a valid Email Address").format(repr(email_address)[:999]))

	user = frappe.new_doc("User")  # type: ignore
	user.email = email_address
	user.first_name = email_address.split("@")[0]
	user.user_type = "Website User"
	user.send_welcome_email = True
	user.insert(ignore_permissions=True)
	return user.name
