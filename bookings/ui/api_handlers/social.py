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

	shown_fields: set[str] = set()
	for key in FIELDS:
		if settings.get("pubprofiles_show_" + key):
			shown_fields.add(key)

	shown_fields.add("full_name")
	shown_fields.add("user_image")

	return frappe.get_all("User", filters={"role": settings.pubprofiles_role}, fields=shown_fields)
