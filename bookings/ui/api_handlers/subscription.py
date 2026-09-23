import frappe
from frappe import _
from frappe.utils import format_date, getdate

from bookings.ui.api_handlers.list import get_list


@frappe.whitelist(allow_guest=True)  # nosemgrep: get_list returns nothing to guests
def get_commitments_summary():
	contracts_enabled = frappe.get_single_value("Booking Settings", "contracts_enabled")
	return {
		"contracts": bool(contracts_enabled and get_list("Booking Contract", limit_page_length=1)),
		"subscriptions": bool(get_list("Subscription", limit_page_length=1)),
	}


@frappe.whitelist()
def cancel_subscription(name: str):
	if not frappe.get_single_value("Booking Settings", "allow_subscription_cancellation"):
		frappe.throw(_("Subscriptions cannot be cancelled from the portal"), frappe.PermissionError)

	if not get_list("Subscription", filters={"name": name}):
		frappe.throw(_("Subscription {0} not found").format(name), frappe.DoesNotExistError)

	subscription = frappe.get_doc("Subscription", name)
	if subscription.cancellation_date:
		frappe.throw(_("Subscription {0} is already cancelled").format(name))
	# A missing or past period end would cancel immediately instead of at the end of a paid period
	if not subscription.current_invoice_end or getdate(subscription.current_invoice_end) < getdate():
		frappe.throw(
			_("Subscription {0} has no billing period in progress, please contact us to cancel it").format(
				name
			)
		)

	subscription.cancel_subscription(ignore_permissions=True)
	subscription.add_comment(
		"Info",
		_("Cancelled by the customer from the portal, ends on {0}").format(
			format_date(subscription.cancellation_date)
		),
	)
	return subscription.cancellation_date
