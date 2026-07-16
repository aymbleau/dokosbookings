# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class BookingCreditType(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from bookings.bookings.doctype.booking_credit_type_conversions.booking_credit_type_conversions import (
			BookingCreditTypeConversions,
		)

		allow_negative_balance: DF.Check
		conversion_table: DF.Table[BookingCreditTypeConversions]
		credits: DF.Int
		disabled: DF.Check
		item: DF.Link
		label: DF.Data
		negative_balance_limit: DF.Int
		uom: DF.Link
		validity: DF.Duration | None
	# end: auto-generated types

	def validate(self):
		self.validate_item_uom()
		self.validate_conversions()

	def validate_item_uom(self):
		"""Ensure the invoicing UOM is consistent with the item it is attached to.

		Credits are only attributed when a Sales Invoice line's (item, uom) pair matches
		this credit type exactly (see ``_add_booking_credits``). A UOM that is not
		configured on the item can therefore never be matched, so we block it here and
		warn when the UOM has no Item Price (it would not be sold on the portal).
		"""
		if not (self.item and self.uom):
			return

		valid_uoms = get_item_uoms_list(self.item)
		if self.uom not in valid_uoms:
			frappe.throw(
				_("UOM {0} is not configured on item {1}. Allowed UOMs: {2}.").format(
					frappe.bold(self.uom),
					frappe.bold(self.item),
					", ".join(valid_uoms) or _("none"),
				),
				title=_("Inconsistent unit of measure"),
			)

		if not frappe.db.exists("Item Price", {"item_code": self.item, "uom": self.uom}):
			frappe.msgprint(
				_(
					"There is no Item Price for {0} in {1}. Credits are only attributed for the UOM actually sold, so this credit type may never be triggered."
				).format(frappe.bold(self.item), frappe.bold(self.uom)),
				title=_("No price for this unit of measure"),
				indicator="orange",
			)

	def validate_conversions(self):
		seen = set()
		for conversion in self.conversion_table:
			if (conversion.booking_resource, conversion.uom) in seen:
				self.remove(conversion)
				continue
			seen.add((conversion.booking_resource, conversion.uom))


def get_item_uoms_list(item: str) -> list[str]:
	"""Return the UOMs configured on an item: its stock UOM plus its conversion table."""
	item_doc = frappe.get_cached_doc("Item", item)
	uoms = [item_doc.stock_uom] if item_doc.stock_uom else []
	uoms += [row.uom for row in item_doc.uoms]

	seen = set()
	return [uom for uom in uoms if uom and not (uom in seen or seen.add(uom))]


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_item_uoms(doctype, txt, searchfield, start, page_len, filters):
	"""Link-field query: restrict UOM choices to those configured on the given item."""
	item = (filters or {}).get("item")
	if not item:
		return []

	uoms = get_item_uoms_list(item)
	if txt:
		uoms = [uom for uom in uoms if txt.lower() in uom.lower()]

	return [[uom] for uom in uoms]
