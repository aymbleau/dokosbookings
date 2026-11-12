import json

import frappe
from frappe import _

from bookings import __version__
from bookings.bookings.shopping_cart.cart import get_party
from bookings.bookings.utils.multicompany import read_request_venue

no_cache = 1


def get_context(context):
	context.frappe_version = frappe.__version__
	context.bookings_version = __version__
	context.site_name = frappe.local.site
	context.favicon = get_favicon()

	# For guests too: `?venue=` / `?selected_company=` choose the company that invoices.
	read_request_venue()

	if frappe.session.user != "Guest":
		context.csrf_token = frappe.sessions.get_csrf_token()
		get_party()
		frappe.db.commit()  # nosemgrep

	messages = frappe.translate.get_translations_from_apps(frappe.local.lang, ["frappe", "bookings"])
	context.translated_messages = json.dumps(messages)

	return context


@frappe.whitelist(methods=["POST"], allow_guest=True)
def get_context_for_dev():
	if not frappe.conf.developer_mode:
		frappe.throw(_("This method is only meant for developer mode"))
	return get_boot()


def get_boot():
	messages = frappe.translate.get_translations_from_apps(frappe.local.lang, ["frappe", "bookings"])
	return frappe._dict(
		{
			"frappe_version": frappe.__version__,
			"default_route": get_default_route(),
			"site_name": frappe.local.site,
			"read_only_mode": frappe.flags.read_only,
			"csrf_token": frappe.sessions.get_csrf_token(),
			"favicon": get_favicon(),
			"translated_messages": json.dumps(messages),
		}
	)


def get_default_route():
	return "/bookings-ui"


def get_favicon():
	return frappe.db.get_single_value("Website Settings", "favicon") or "/assets/frappe/images/favicon.png"
