# Copyright (c) 2025, Dokos SAS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, now_datetime


class EventSlotBooking(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		ends_on: DF.Datetime | None
		event_slot: DF.Link
		slot_title: DF.Data | None
		starts_on: DF.Datetime | None
		user: DF.Link
		user_name: DF.Data | None
	# end: auto-generated types

	def validate(self):
		self.check_slots_number()

	def on_update(self):
		self.update_slot()

	def after_delete(self):
		self.update_slot()

	def check_slots_number(self):
		slots_limit: int = frappe.db.get_value("Event Slot", self.event_slot, "available_bookings")
		count: int = frappe.db.count("Event Slot Booking", filters={"event_slot": self.event_slot})

		if self.is_new():
			count += 1

		if count > slots_limit:
			frappe.throw(_("Only {0} users can be booked against this event slot").format(cint(slots_limit)))

	def update_slot(self):
		users = [
			x.user
			for x in frappe.get_all(
				"Event Slot Booking", filters={"event_slot": self.event_slot}, fields=["user"]
			)
		]
		frappe.db.set_value("Event Slot", self.event_slot, "already_booked", len(users))
		frappe.db.set_value(
			"Event Slot", self.event_slot, "registered_emails", ",".join(users) if users else ""
		)


@frappe.whitelist()
def register_for_slot(slot, user=None):
	frappe.get_doc(
		{"doctype": "Event Slot Booking", "event_slot": slot, "user": user or frappe.session.user}
	).insert(ignore_permissions=True)


PAST_SLOT_BOOKINGS_LIMIT = 20


@frappe.whitelist()
def get_my_slot_bookings():
	"""Return the event slots the current user is registered for.

	Upcoming slots come first in chronological order. Past slots come most recent first,
	limited to the last PAST_SLOT_BOOKINGS_LIMIT ones.
	"""
	if frappe.session.user == "Guest":
		return {"upcoming": [], "past": []}

	booking = frappe.qb.DocType("Event Slot Booking")
	slot = frappe.qb.DocType("Event Slot")
	now = now_datetime()
	# The title and the description are read from the slot, which is the reference.
	query = (
		frappe.qb.from_(booking)
		.join(slot)
		.on(slot.name == booking.event_slot)
		.select(
			booking.name,
			booking.event_slot,
			slot.slot_title,
			slot.starts_on,
			slot.ends_on,
			slot.description,
		)
		.where(booking.user == frappe.session.user)
	)
	upcoming = query.where(slot.ends_on >= now).orderby(slot.starts_on).run(as_dict=True)
	past = (
		query.where(slot.ends_on < now)
		.orderby(slot.starts_on, order=frappe.qb.desc)
		.limit(PAST_SLOT_BOOKINGS_LIMIT)
		.run(as_dict=True)
	)
	return {"upcoming": upcoming, "past": past}
