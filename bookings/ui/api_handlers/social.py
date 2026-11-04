import frappe

from bookings.ui.utils import ui_get_settings

FIELDS = [
	"bio",
	"interest",
	"email",
	"phone",
	"birth_date",
	"website",
]


@frappe.whitelist(allow_guest=True)
def list_published_profiles():
	settings = ui_get_settings()
	if not settings.pubprofiles_enabled or not settings.pubprofiles_role:
		return []

	if frappe.session.user == "Guest" and not settings.get("pubprofiles_allow_guest"):
		return []

	shown_fields: set[str] = set()
	for key in FIELDS:
		if settings.get("pubprofiles_show_" + key):
			shown_fields.add(key)

	shown_fields.add("full_name")
	shown_fields.add("user_image")

	users_with_role = frappe.get_all(
		"Has Role",
		filters={"parenttype": "User", "role": settings.pubprofiles_role},
		pluck="parent",
		distinct=True,
	)
	if not users_with_role:
		return []

	return frappe.get_all(
		"User",
		filters={"name": ("in", users_with_role), "enabled": 1},
		fields=list(shown_fields),
		order_by="full_name asc",
	)
