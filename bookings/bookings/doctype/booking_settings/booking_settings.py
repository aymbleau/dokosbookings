# Copyright (c) 2024, Dokos SAS and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class BookingSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from bookings.bookings.doctype.booking_portal_links.booking_portal_links import BookingPortalLinks
		from frappe.types import DF

		contract_notification_template: DF.Link | None
		contracts_enabled: DF.Check
		invoices_enabled: DF.Check
		links: DF.Table[BookingPortalLinks]
		orders_enabled: DF.Check
		perm_management_enabled: DF.Check
		pubprofiles_enabled: DF.Check
		pubprofiles_role: DF.Link | None
		pubprofiles_show_bio: DF.Check
		pubprofiles_show_birth_date: DF.Check
		pubprofiles_show_email: DF.Check
		pubprofiles_show_interest: DF.Check
		pubprofiles_show_phone: DF.Check
		pubprofiles_show_website: DF.Check
		redirect_old_pages_to_new_portal: DF.Check
		tickets_enabled: DF.Check
	# end: auto-generated types

	pass
