from contextlib import contextmanager

import frappe
from erpnext.selling.doctype.quotation.quotation import Quotation
from frappe import _

from bookings.bookings.doctype.booking_deposit.booking_deposit import set_deposit_taxes
from bookings.bookings.shopping_cart.product_info import get_product_info_for_website


class BookingQuotation(Quotation):
	def validate(self):
		self.validate_multicompany_items()
		with self._ignore_account_permission_for_trusted_cart():
			super().validate()

	@contextmanager
	def _ignore_account_permission_for_trusted_cart(self):
		"""Bypass ERPNext's Account read/select check for trusted server-side cart saves.

		Cart flows save the Quotation with a document-level ``ignore_permissions`` flag
		while running as an unprivileged portal user. Since upstream ERPNext PR #56745,
		building the payment schedule during ``super().validate()`` hard-checks Account
		read/select permission on the party's receivable account
		(``erpnext.accounts.party.get_party_account``) — which portal users lack.
		Honour the trusted-save intent through the documented ``ignore_account_permission``
		escape hatch (see ``erpnext/accounts/party.py``).
		"""
		if not (self.flags.ignore_permissions and self.order_type == "Shopping Cart"):
			yield
			return

		previous = frappe.flags.get("ignore_account_permission")
		frappe.flags.ignore_account_permission = True
		try:
			yield
		finally:
			frappe.flags.ignore_account_permission = previous

	def validate_multicompany_items(self):
		"""Drop cart items that aren't available for the selected company (multi-company mode).

		Ported from the former ``WebshopQuotation`` — multi-company is a bookings concern.
		"""
		if self.order_type != "Shopping Cart" or not frappe.db.exists("DocType", "Booking Settings"):
			return

		from bookings.bookings.utils.multicompany import (
			get_visible_names,
			is_enabled,
			remember_dropped_items,
		)

		if not is_enabled():
			return

		# Items without company tags are available for every company.
		visible = get_visible_names("Item", [item.item_code for item in self.items], self.company)
		kept_items, deleted_items = [], []
		for item in self.items:
			if item.item_code in visible:
				kept_items.append(item)
			else:
				if item.resource_booking:
					# delete the row first to avoid a foreign key error
					item.delete(ignore_permissions=True)
					frappe.delete_doc("Resource Booking", item.resource_booking, ignore_permissions=True)
				deleted_items.append(item)

		self.items = kept_items
		if not kept_items:
			frappe.throw(
				_(
					"The shopping cart has been emptied because none of the items are available in the selected company."
				),
				frappe.MandatoryError,
			)
		if deleted_items:
			names = [item.item_name or item.item_code for item in deleted_items]
			remember_dropped_items(names)
			frappe.msgprint(
				_("These items are not available for {0} and were removed from the cart: {1}").format(
					self.company, ", ".join(names)
				)
			)

	def on_cancel(self):
		super().on_cancel()
		item_bookings = [item.resource_booking for item in self.items if item.resource_booking]
		if item_bookings:
			frappe.msgprint(
				_("Would you like to cancel the associated resource bookings ?"),
				primary_action={
					"server_action": "bookings.controllers.sales_order.cancel_item_bookings",
					"args": {
						"names": item_bookings,
					},
					"hide_on_success": True,
					"label": _("Cancel bookings"),
				},
			)


def on_cart_item_update(quotation, quotation_items, request_args):
	items = [item.item_code for item in quotation.get("items")]
	if contract_types := get_contract_types(items):
		add_contract_fees(quotation, contract_types[0])


def on_cart_item_removal(quotation, quotation_items, request_args):
	for contract_type in get_contract_types([request_args.get("item_code")]):
		remove_contract_fees(quotation, quotation_items, contract_type)


def get_contract_types(items):
	return [
		ct
		for ct in frappe.get_all(
			"Booking Contract Type",
			filters={"disabled": 0, "recurring_billing_item": ("in", items)},
			fields=["name", "recurring_billing_item"],
			distinct=1,
		)
	]


def add_contract_fees(quotation, contract_type):
	contract_type_doc = frappe.get_cached_doc("Booking Contract Type", contract_type)

	if contract_type_doc.one_time_billing_item and not any(
		item for item in quotation.get("items") if item.item_code == contract_type_doc.one_time_billing_item
	):
		info = get_product_info_for_website(contract_type_doc.one_time_billing_item, True)
		quotation.append(
			"items",
			{
				"qty": 1,
				"item_code": contract_type_doc.one_time_billing_item,
				"rate": info.get("product_info", {}).get("price", {}).get("price_list_rate"),
			},
		)


def remove_contract_fees(quotation, quotation_items: list, contract_type):
	contract_type_doc = frappe.get_doc("Booking Contract Type", contract_type)

	if contract_type_doc.deposits:
		set_deposit_taxes(quotation, [])

	items_to_keep = []
	if contract_type_doc.one_time_billing_item:
		for item in quotation_items:
			if item.item_code != contract_type_doc.one_time_billing_item:
				items_to_keep.append(item)

	quotation_items.clear()
	quotation_items.extend(items_to_keep)


def on_transaction_validation(doc, method):
	items = [item.item_code for item in doc.get("items")]
	if contract_types := get_contract_types(items):
		if deposits := frappe.get_cached_doc("Booking Contract Type", contract_types[0].name).deposits:
			set_deposit_taxes(doc, deposits)


def update_item_bookings(doc, method=None):
	for item in doc.items:
		if item.resource_booking:
			booking = frappe.get_doc("Resource Booking", item.resource_booking)
			if booking.party_type != doc.quotation_to or booking.party_name != doc.party_name:
				booking.party_type = doc.quotation_to
				booking.party_name = doc.party_name
				booking.save(ignore_permissions=True)

			if booking.deduct_booking_credits and booking.credits_have_been_deducted():
				item.is_free_item = True
				item.rate = 0.0
				item.discount_percentage = 100.0
