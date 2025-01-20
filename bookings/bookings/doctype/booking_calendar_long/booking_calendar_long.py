# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class BookingCalendarLong(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		booking_lead_time: DF.Duration | None
		cancellation_delay: DF.Duration | None
		manager_notification_frequency: DF.Literal[
			"Non", "1 jour avant", "3 jours avant", "7 jours avant"
		]
		start_time_flexible: DF.Check
		start_time_from: DF.Time | None
		start_time_to: DF.Time | None
		title: DF.Data | None
	# end: auto-generated types

	pass
