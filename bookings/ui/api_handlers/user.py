import frappe
from frappe.utils import getdate

from bookings.bookings.doctype.booking_badge.booking_badge import get_user_badges


@frappe.whitelist(allow_guest=True)  # nosemgrep
def get_user_info():
	user = frappe.session.user
	info = {"badges": [], "has_active_badge_types": False}

	if user == "Guest":
		return info

	info["badges"] = get_user_badges(user)
	info["has_active_badge_types"] = bool(
		frappe.db.exists("Booking Badge Type", {"disabled": 0})
	)
	info["roles"] = frappe.get_roles(user)
	info["can_create_guide"] = frappe.has_permission("Bookings Creation Guide", "create")

	frappe.utils.add_user_info(user, info)

	# This is not a typo
	info["user"] = info[user]  # type: ignore

	return info


@frappe.whitelist()
def list_my_badges() -> list[dict]:
	"""Return the current user's submitted Booking Badges with display metadata.

	Used by the "My account → My badges" panel. Sorted with active badges first,
	then those nearest to expiration.
	"""
	user = frappe.session.user
	if user == "Guest":
		return []

	badges = frappe.get_all(
		"Booking Badge",
		filters={"user": user, "docstatus": 1},
		fields=["name", "badge_type", "status", "expiration_date", "creation"],
	)

	status_rank = {"Active": 0, "Expired": 1, "Cancelled": 2}
	far_future = getdate("9999-12-31")
	badges.sort(
		key=lambda b: (
			status_rank.get(b.get("status"), 99),
			getdate(b.get("expiration_date")) if b.get("expiration_date") else far_future,
		)
	)
	return badges
