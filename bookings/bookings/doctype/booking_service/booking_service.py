# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class BookingService(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		description: DF.TextEditor | None
		icon: DF.Literal[
			"",
			"Arrow Circle",
			"Check",
			"Clock",
			"Credit Card Plus",
			"Desk",
			"Link",
			"Mail",
			"Meeting",
			"Monitor",
			"Mug",
			"Phone",
			"Phone Call",
			"Pin",
			"Printer",
			"Surface Area",
			"Tram",
			"User",
			"Wheelchair",
			"Wi-Fi",
		]
		label: DF.Data
	# end: auto-generated types

	pass
