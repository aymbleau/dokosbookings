# Copyright (c) 2026, Dokos SAS and Contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from bookings.controllers.auto_reconciliation import (
	_extract_contract_names,
	_get_unpaid_invoices_for_contracts,
	reconcile_booking_contracts,
)


def _get_company():
	"""Return a root-level company that has a fiscal year covering today."""
	from erpnext.accounts.utils import get_fiscal_years

	for company in frappe.get_all(
		"Company",
		filters={"parent_company": ("is", "not set")},
		pluck="name",
		order_by="creation",
	):
		try:
			get_fiscal_years(nowdate(), company=company)
			return company
		except Exception:
			continue

	frappe.throw("No company with a valid fiscal year for today found on this site")


def _get_or_create_customer(company):
	name = "_Test Auto Reconciliation Customer"
	if frappe.db.exists("Customer", name):
		return name

	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": name,
			"customer_type": "Company",
			"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}),
			"territory": frappe.db.get_value("Territory", {"is_group": 0}),
			"company": company,
		}
	)
	customer.insert(ignore_permissions=True)
	return customer.name


class TestAutoReconciliation(IntegrationTestCase):
	"""Tests for auto-reconciliation of bank transactions with Booking Contract invoices.

	All DB changes are rolled back by IntegrationTestCase at class teardown,
	so no explicit cleanup is needed.
	"""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()

		cls.company = _get_company()
		cls.abbr = frappe.get_cached_value("Company", cls.company, "abbr")
		cls.customer = _get_or_create_customer(cls.company)

		cls.gl_account = _get_or_create_bank_gl_account(cls.company, cls.abbr)
		cls.bank = _create_bank("_Test Auto Reconcile Bank")
		cls.bank_account = _create_bank_account(
			"_Test Auto Reconcile BA", cls.gl_account, cls.company, cls.bank
		)
		cls.contract = _create_booking_contract(cls.customer, cls.company)

	def setUp(self):
		super().setUp()
		frappe.db.savepoint("test_auto_reconciliation")
		# BankReconciliation.make_payment_entries calls frappe.db.commit() which
		# would destroy our savepoint. Neutralize it during tests.
		self._commit_patcher = patch("frappe.db.commit")
		self._commit_patcher.start()

	def tearDown(self):
		self._commit_patcher.stop()
		frappe.db.rollback(save_point="test_auto_reconciliation")
		super().tearDown()

	# --- extraction tests ---

	def test_extract_contract_names_from_reference_number(self):
		"""Contract name embedded in a typical SEPA bank reference."""
		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=100,
			reference_number=f"VIR SEPA {self.contract.name} LOYER MARS 2026",
		)

		names = _extract_contract_names(bt)
		self.assertEqual(names, {self.contract.name})

	def test_extract_contract_names_from_description(self):
		"""Contract name in a verbose bank description with customer info."""
		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=100,
			description=(f"VIR SEPA RECU /MOTIF {self.contract.name}" " /DE DUPONT JEAN /REF NOTPROVIDED"),
		)

		names = _extract_contract_names(bt)
		self.assertEqual(names, {self.contract.name})

	def test_extract_contract_names_no_match(self):
		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=100,
			reference_number=f"VIR SEPA LOYER MARS 2026 REF-{frappe.generate_hash(length=6)}",
		)

		names = _extract_contract_names(bt)
		self.assertEqual(names, set())

	def test_extract_contract_names_case_insensitive(self):
		"""Bank feeds may normalize casing — matching should still work."""
		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=100,
			reference_number=f"vir sepa {self.contract.name.lower()} loyer",
		)

		names = _extract_contract_names(bt)
		self.assertEqual(names, {self.contract.name})

	# --- invoice query tests ---

	def test_get_unpaid_invoices_fifo_order(self):
		"""Invoices should be returned oldest first."""
		si_old = _create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=100,
			posting_date=add_days(nowdate(), -30),
		)
		si_new = _create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=200,
			posting_date=nowdate(),
		)

		bt = _make_bank_transaction(bank_account=self.bank_account, deposit=300)
		invoices = _get_unpaid_invoices_for_contracts({self.contract.name}, bt)
		invoice_names = [inv["name"] for inv in invoices]
		self.assertGreaterEqual(len(invoice_names), 2)
		self.assertIn(si_old.name, invoice_names)
		self.assertIn(si_new.name, invoice_names)
		# FIFO: older invoice should appear before newer one
		self.assertLess(invoice_names.index(si_old.name), invoice_names.index(si_new.name))

	# --- reconciliation tests ---

	def test_reconcile_single_invoice_exact_amount(self):
		"""A bank transaction matching the exact invoice amount should fully reconcile."""
		si = _create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=500,
		)

		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=500,
			reference_number=f"{self.contract.name} {frappe.generate_hash(length=6)}",
		)

		reconcile_booking_contracts(bt)

		bt_doc = frappe.get_doc("Bank Transaction", bt["name"])
		self.assertEqual(len(bt_doc.payment_entries), 1)

		pe = frappe.get_doc("Payment Entry", bt_doc.payment_entries[0].payment_entry)
		self.assertEqual(pe.paid_amount, 500)
		self.assertEqual(len(pe.references), 1)
		self.assertEqual(pe.references[0].reference_name, si.name)
		self.assertEqual(pe.references[0].allocated_amount, 500)

	def test_reconcile_multiple_invoices_fifo(self):
		"""When the bank amount covers multiple invoices, a single PE with multiple refs is created."""
		si_old = _create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=100,
			posting_date=add_days(nowdate(), -20),
		)
		si_new = _create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=200,
			posting_date=add_days(nowdate(), -5),
		)

		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=300,
			reference_number=f"{self.contract.name} {frappe.generate_hash(length=6)}",
		)

		reconcile_booking_contracts(bt)

		bt_doc = frappe.get_doc("Bank Transaction", bt["name"])
		self.assertEqual(len(bt_doc.payment_entries), 1)

		pe = frappe.get_doc("Payment Entry", bt_doc.payment_entries[0].payment_entry)
		refs = [r for r in pe.references if r.reference_doctype == "Sales Invoice"]
		self.assertEqual(len(refs), 2)
		self.assertEqual(refs[0].reference_name, si_old.name)
		self.assertEqual(refs[0].allocated_amount, 100)
		self.assertEqual(refs[1].reference_name, si_new.name)
		self.assertEqual(refs[1].allocated_amount, 200)

	def test_reconcile_partial_payment(self):
		"""When the bank amount is less than total outstanding, FIFO partial allocation."""
		_create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=100,
			posting_date=add_days(nowdate(), -30),
		)
		_create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=100,
			posting_date=add_days(nowdate(), -20),
		)
		_create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=100,
			posting_date=add_days(nowdate(), -10),
		)

		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=250,
			reference_number=f"{self.contract.name} {frappe.generate_hash(length=6)}",
		)

		reconcile_booking_contracts(bt)

		bt_doc = frappe.get_doc("Bank Transaction", bt["name"])
		self.assertEqual(len(bt_doc.payment_entries), 1)

		pe = frappe.get_doc("Payment Entry", bt_doc.payment_entries[0].payment_entry)
		self.assertEqual(pe.paid_amount, 250)
		refs = [r for r in pe.references if r.reference_doctype == "Sales Invoice"]
		self.assertEqual(len(refs), 3)
		self.assertEqual(refs[0].allocated_amount, 100)
		self.assertEqual(refs[1].allocated_amount, 100)
		self.assertEqual(refs[2].allocated_amount, 50)

	def test_no_reconciliation_when_no_unpaid_invoices(self):
		"""Nothing should happen if all invoices for the contract are already paid."""
		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=100,
			reference_number=f"{self.contract.name} {frappe.generate_hash(length=6)}",
		)

		reconcile_booking_contracts(bt)

		bt_doc = frappe.get_doc("Bank Transaction", bt["name"])
		self.assertEqual(len(bt_doc.payment_entries), 0)

	def test_skip_already_reconciled_transaction(self):
		"""Transactions with unallocated_amount == 0 should be skipped."""
		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=100,
			reference_number=f"{self.contract.name} {frappe.generate_hash(length=6)}",
		)
		frappe.db.set_value("Bank Transaction", bt["name"], "unallocated_amount", 0)
		bt["unallocated_amount"] = 0

		reconcile_booking_contracts(bt)

		bt_doc = frappe.get_doc("Bank Transaction", bt["name"])
		self.assertEqual(len(bt_doc.payment_entries), 0)

	def test_updates_dict_unallocated_amount_after_reconciliation(self):
		"""After reconciliation, the in-memory dict's unallocated_amount should be synced
		so downstream hooks see the reduced value.
		"""
		_create_and_submit_invoice(
			self.company,
			self.customer,
			self.contract.name,
			rate=200,
		)

		bt = _make_bank_transaction(
			bank_account=self.bank_account,
			deposit=200,
			reference_number=f"{self.contract.name} {frappe.generate_hash(length=6)}",
			description=f"VIR {self.contract.name} paiement mensuel",
		)

		reconcile_booking_contracts(bt)

		self.assertEqual(bt["unallocated_amount"], 0)


# --- helpers ---


def _get_or_create_bank_gl_account(company, abbr):
	account_name = f"_Test Auto Reconcile Bank - {abbr}"
	if frappe.db.exists("Account", account_name):
		return account_name

	parent = frappe.db.get_value(
		"Account",
		{"company": company, "account_type": "Bank", "is_group": 1},
	) or frappe.db.get_value(
		"Account",
		{"company": company, "root_type": "Asset", "is_group": 1},
	)

	account = frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": "_Test Auto Reconcile Bank",
			"company": company,
			"parent_account": parent,
			"account_type": "Bank",
			"is_group": 0,
		}
	)
	account.insert(ignore_if_duplicate=True)
	return account.name


def _create_bank(bank_name):
	if not frappe.db.exists("Bank", bank_name):
		frappe.get_doc({"doctype": "Bank", "bank_name": bank_name}).insert(ignore_if_duplicate=True)
	return bank_name


def _create_bank_account(account_name, gl_account, company, bank):
	existing = frappe.db.get_value("Bank Account", {"account_name": account_name})
	if existing:
		return existing

	ba = frappe.get_doc(
		{
			"doctype": "Bank Account",
			"account_name": account_name,
			"account": gl_account,
			"company": company,
			"bank": bank,
			"is_company_account": 1,
		}
	).insert(ignore_if_duplicate=True)
	return ba.name


def _create_booking_contract(customer, company):
	"""Create a minimal Booking Contract for testing.

	Uses ignore flags since we only need the contract name to exist in the DB
	for auto-reconciliation matching — the full contract setup chain is not needed.
	"""
	contract = frappe.get_doc(
		{
			"doctype": "Booking Contract",
			"customer": customer,
			"company": company,
			"contract_start_date": nowdate(),
		}
	)
	contract.flags.ignore_validate = True
	contract.flags.ignore_mandatory = True
	contract.flags.ignore_permissions = True
	contract.flags.ignore_links = True
	contract.insert()
	return contract


def _create_and_submit_invoice(company, customer, contract_name, rate=100, posting_date=None):
	"""Create and submit a Sales Invoice linked to a Booking Contract."""
	income_account = frappe.db.get_value(
		"Account", {"company": company, "account_type": "Income Account", "is_group": 0}
	) or frappe.db.get_value("Account", {"company": company, "root_type": "Income", "is_group": 0})

	debit_to = frappe.db.get_value(
		"Account", {"company": company, "account_type": "Receivable", "is_group": 0}
	)

	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"company": company,
			"customer": customer,
			"debit_to": debit_to,
			"booking_contract": contract_name,
			"posting_date": posting_date or nowdate(),
			"set_posting_time": 1 if posting_date else 0,
			"currency": frappe.get_cached_value("Company", company, "default_currency"),
			"items": [
				{
					"item_name": "Test Service",
					"description": "Test Service",
					"qty": 1,
					"rate": rate,
					"income_account": income_account,
				}
			],
		}
	)
	si.insert(ignore_permissions=True)
	si.submit()
	return si


def _make_bank_transaction(bank_account, deposit=0, reference_number=None, description=None):
	"""Create a submitted Bank Transaction and return it as a dict.

	The dict mirrors what the client sends to auto_bank_reconciliation:
	plain dict with `amount` (deposit - withdrawal) and string `date`.
	"""
	company = frappe.get_cached_value("Bank Account", bank_account, "company")
	currency = frappe.get_cached_value("Company", company, "default_currency")

	bt = frappe.get_doc(
		{
			"doctype": "Bank Transaction",
			"bank_account": bank_account,
			"date": nowdate(),
			"deposit": deposit,
			"currency": currency,
			"reference_number": reference_number or frappe.generate_hash(length=10),
			"description": description,
		}
	)
	bt.insert()
	bt.submit()
	bt.reload()

	bt_dict = bt.as_dict()
	bt_dict["amount"] = deposit
	bt_dict["date"] = str(bt_dict["date"])
	return bt_dict
