# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

import frappe
from frappe.email.doctype.notification.notification import get_context
from frappe.modules.import_file import read_doc_from_file
from frappe.utils import add_days, add_months, getdate, nowdate

from bookings.tests.utils import BookingsTestSuite
from bookings.ui.api_handlers.documents import get_portal_document_status


def make_template(rrule=None):
	return frappe.get_doc(
		{
			"doctype": "Booking Document Template",
			"template_title": f"Insurance {frappe.generate_hash(length=6)}",
			"has_expiration_rule": 1 if rrule else 0,
			"rrule": rrule,
		}
	).insert(ignore_permissions=True)


def make_document(template, document_date=None, expiration_date=None, submit=True, **extra):
	document = frappe.get_doc(
		{
			"doctype": "Booking Document",
			"booking_document_template": template.name,
			"customer": "_Test Customer",
			"file": "/private/files/insurance.pdf",
			"document_date": document_date or nowdate(),
			"expiration_date": expiration_date,
			**extra,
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


class IntegrationTestBookingDocumentValidation(BookingsTestSuite):
	def test_a_new_document_is_pending(self):
		document = make_document(make_template())

		self.assertEqual(document.validation_status, "Pending")
		self.assertEqual(document.docstatus, 1)

	def test_a_value_given_on_creation_is_ignored(self):
		document = make_document(make_template(), validation_status="Approved", submit=False)

		self.assertEqual(document.validation_status, "Pending")

	def test_approve_keeps_the_date_status(self):
		document = make_document(make_template())
		status_before = document.status

		document.approve()
		document.reload()

		self.assertEqual(document.validation_status, "Approved")
		self.assertEqual(document.status, status_before)
		self.assertEqual(document.docstatus, 1)

	def test_reject_needs_a_reason(self):
		document = make_document(make_template())

		with self.assertRaises(frappe.ValidationError):
			document.reject("  ")

	def test_reject_stores_the_reason_and_approve_clears_it(self):
		document = make_document(make_template())

		document.reject("The scan is unreadable")
		document.reload()
		self.assertEqual(document.validation_status, "Rejected")
		self.assertEqual(document.rejection_reason, "The scan is unreadable")

		document.approve()
		document.reload()
		self.assertEqual(document.validation_status, "Approved")
		self.assertFalse(document.rejection_reason)

	def test_a_draft_cannot_be_reviewed(self):
		document = make_document(make_template(), submit=False)

		with self.assertRaises(frappe.ValidationError):
			document.approve()

	def test_a_new_upload_replaces_an_older_rejected_one(self):
		template = make_template()
		# Same expiration date: the newest upload wins.
		expiration_date = add_days(nowdate(), 30)
		old = make_document(template, document_date=add_days(nowdate(), -5), expiration_date=expiration_date)
		old.reject("Wrong document")
		new = make_document(template, expiration_date=expiration_date)

		last = template.get_last_document_for(user=None, customer=frappe._dict(name="_Test Customer"))

		self.assertEqual(last.name, new.name)
		self.assertEqual(get_portal_document_status(last), "Pending Validation")

	def test_a_newer_rejected_document_hides_an_older_approved_one(self):
		template = make_template()
		# Same expiration date: the newest upload wins.
		expiration_date = add_days(nowdate(), 30)
		old = make_document(template, document_date=add_days(nowdate(), -5), expiration_date=expiration_date)
		old.approve()
		new = make_document(template, expiration_date=expiration_date)
		new.reject("The scan is unreadable")

		last = template.get_last_document_for(user=None, customer=frappe._dict(name="_Test Customer"))

		self.assertEqual(last.name, new.name)
		self.assertEqual(last.rejection_reason, "The scan is unreadable")
		self.assertEqual(get_portal_document_status(last), "Rejected")

	def test_the_expiration_date_wins_over_a_newer_upload(self):
		template = make_template()
		old = make_document(template, document_date=add_days(nowdate(), -5))
		old.approve()
		make_document(template, expiration_date=add_days(nowdate(), 30))

		last = template.get_last_document_for(user=None, customer=frappe._dict(name="_Test Customer"))

		self.assertEqual(last.name, old.name)

	def test_when_only_rejected_documents_exist_the_last_one_is_returned(self):
		template = make_template()
		document = make_document(template)
		document.reject("Wrong document")

		last = template.get_last_document_for(user=None, customer=frappe._dict(name="_Test Customer"))

		self.assertEqual(last.name, document.name)
		self.assertEqual(get_portal_document_status(last), "Rejected")

	def test_portal_status(self):
		self.assertEqual(get_portal_document_status({}), "Missing")
		self.assertEqual(
			get_portal_document_status(frappe._dict(validation_status="Pending", status="Active")),
			"Pending Validation",
		)
		self.assertEqual(
			get_portal_document_status(frappe._dict(validation_status="Rejected", status="Active")),
			"Rejected",
		)
		self.assertEqual(
			get_portal_document_status(frappe._dict(validation_status="Approved", status="Expired")),
			"Expired",
		)

	def test_expiring_reminders_skip_rejected_documents(self):
		notification = frappe._dict(
			read_doc_from_file(
				frappe.get_app_path(
					"bookings",
					"bookings",
					"notification",
					"booking_document_expiring___users",
					"booking_document_expiring___users.json",
				)
			)
		)
		template = make_template()
		document = make_document(
			template, document_date=add_days(nowdate(), -30), expiration_date=add_days(nowdate(), 15)
		)
		self.assertTrue(frappe.safe_eval(notification.condition, None, get_context(document)))

		document.reject("Wrong document")
		document.reload()
		self.assertFalse(frappe.safe_eval(notification.condition, None, get_context(document)))
