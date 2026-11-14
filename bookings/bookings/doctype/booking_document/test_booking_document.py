# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.email.doctype.notification.notification import get_context
from frappe.modules.import_file import read_doc_from_file
from frappe.utils import add_days, add_months, getdate, nowdate

from bookings.tests.utils import BookingsTestSuite


def make_template(rrule=None):
	return frappe.get_doc(
		{
			"doctype": "Booking Document Template",
			"template_title": f"Insurance {frappe.generate_hash(length=6)}",
			"has_expiration_rule": 1 if rrule else 0,
			"rrule": rrule,
		}
	).insert(ignore_permissions=True)


def make_document(template, document_date=None, expiration_date=None, submit=True):
	document = frappe.get_doc(
		{
			"doctype": "Booking Document",
			"booking_document_template": template.name,
			"customer": "_Test Customer",
			"file": "/private/files/insurance.pdf",
			"document_date": document_date or nowdate(),
			"expiration_date": expiration_date,
		}
	).insert(ignore_permissions=True)
	if submit:
		document.submit()
	return document


class IntegrationTestBookingDocument(BookingsTestSuite):
	def test_expiration_date_given_by_the_user_is_kept(self):
		template = make_template("RRULE:FREQ=YEARLY;INTERVAL=1")
		expiration = add_months(nowdate(), 3)

		document = make_document(template, expiration_date=expiration)

		self.assertEqual(getdate(document.expiration_date), getdate(expiration))

	def test_expiration_date_defaults_to_the_template_rule(self):
		template = make_template("RRULE:FREQ=YEARLY;INTERVAL=1")

		document = make_document(template, document_date=add_days(nowdate(), -10))

		self.assertEqual(getdate(document.expiration_date), getdate(add_months(add_days(nowdate(), -10), 12)))

	def test_expiration_date_before_the_document_date_is_refused(self):
		template = make_template()

		with self.assertRaises(frappe.ValidationError):
			make_document(template, expiration_date=add_days(nowdate(), -1), submit=False)

	def test_expiring_reminders_skip_replaced_documents(self):
		notification = frappe._dict(
			read_doc_from_file(
				frappe.get_app_path(
					"bookings",
					"bookings",
					"notification",
					"booking_document_expiring___managers",
					"booking_document_expiring___managers.json",
				)
			)
		)
		template = make_template()
		old = make_document(
			template, document_date=add_days(nowdate(), -30), expiration_date=add_days(nowdate(), 15)
		)
		self.assertTrue(frappe.safe_eval(notification.condition, None, get_context(old)))

		# The customer already sent the new version: no reminder for the old one
		make_document(template, expiration_date=add_months(nowdate(), 12))
		self.assertFalse(frappe.safe_eval(notification.condition, None, get_context(old)))
		self.assertTrue(frappe.render_template(notification.subject, get_context(old)))
