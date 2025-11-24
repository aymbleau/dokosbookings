import frappe

from bookings.bookings.doctype.booking_badge.booking_badge import get_user_badges


@frappe.whitelist(allow_guest=True)
def get_user_info():
	user = frappe.session.user
	info = {"badges": []}

	if user == "Guest":
		return info

	info["badges"] = get_user_badges(user)
	info["roles"] = frappe.get_roles(user)

	frappe.utils.add_user_info(user, info)

	# This is not a typo
	info["user"] = info[user]  # type: ignore

	return info
