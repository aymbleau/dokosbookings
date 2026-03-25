import re

import frappe
from frappe.utils import flt


def reconcile_booking_contracts(bank_transaction):
	"""Auto-reconciliation hook: match bank transactions to unpaid invoices by Booking Contract name.

	Called by erpnext via the `auto_reconciliation_methods` hook for each bank transaction
	during auto-reconciliation. Searches the transaction's reference_number and description
	for Booking Contract names, then reconciles with unpaid invoices (FIFO, oldest first).
	"""
	if flt(bank_transaction.get("unallocated_amount")) <= 0:
		return

	contract_names = _extract_contract_names(bank_transaction)
	if not contract_names:
		return

	invoices = _get_unpaid_invoices_for_contracts(contract_names, bank_transaction)
	if not invoices:
		return

	_reconcile_invoices(bank_transaction, invoices)


def _extract_contract_names(bank_transaction):
	"""Find Booking Contract names in bank transaction reference_number and description.

	Scans references using all known Series prefixes (same approach as erpnext's standard
	auto-reconciliation), then confirms matches exist as Booking Contracts.
	"""
	series = frappe.qb.DocType("Series")
	prefixes = [p for p in frappe.qb.from_(series).select(series.name).run(pluck=True) if p]

	candidates = set()
	for prefix in prefixes:
		search_regex = rf"{re.escape(prefix)}[^ ]*"
		for field in ("reference_number", "description"):
			text = bank_transaction.get(field)
			if text:
				candidates.update(re.findall(search_regex, text, re.IGNORECASE))

	if not candidates:
		return set()

	# Case-insensitive regex may produce lowercase candidates (e.g. "book-ct-00001").
	# The IN filter still matches because MariaDB's default collation is case-insensitive.
	return set(
		frappe.get_all(
			"Booking Contract",
			filters={"name": ("in", candidates)},
			pluck="name",
		)
	)


def _get_unpaid_invoices_for_contracts(contract_names, bank_transaction):
	"""Return unpaid Sales Invoice docs for the given Booking Contracts, oldest first.

	Filters to the bank transaction's company currency and returns full document
	dicts suitable for BankReconciliation.
	"""
	company = frappe.get_cached_value("Bank Account", bank_transaction.get("bank_account"), "company")
	bt_currency = frappe.get_cached_value("Company", company, "default_currency")

	si = frappe.qb.DocType("Sales Invoice")
	invoice_names = (
		frappe.qb.from_(si)
		.select(si.name)
		.where(si.docstatus == 1)
		.where(si.outstanding_amount > 0)
		.where(si.currency == bt_currency)
		.where(si.booking_contract.isin(list(contract_names)))
		.orderby(si.posting_date)
		.orderby(si.name)
		.run(pluck=True)
	)

	if not invoice_names:
		return []

	# BankReconciliation needs the full document shape. N get_doc calls is acceptable
	# here — a contract typically has a handful of unpaid invoices (monthly billing).
	return [frappe.get_doc("Sales Invoice", name).as_dict() for name in invoice_names]


def _normalize_bank_transaction_dict(bank_transaction):
	"""Coerce a Bank Transaction Document or plain dict into the shape BankReconciliation expects.

	BankReconciliation (called from the client) expects a plain dict with a numeric `amount`
	field (deposit - withdrawal) and an ISO-formatted date string. In tests we pass a Document,
	so we normalise here rather than in every call site.
	"""
	bt_dict = bank_transaction if isinstance(bank_transaction, dict) else bank_transaction.as_dict()
	if not bt_dict.get("amount"):
		bt_dict["amount"] = flt(bt_dict.get("deposit", 0)) - flt(bt_dict.get("withdrawal", 0))
	if hasattr(bt_dict.get("date"), "isoformat"):
		bt_dict["date"] = bt_dict["date"].isoformat()
	return bt_dict


def _reconcile_invoices(bank_transaction, invoices):
	"""Delegate to erpnext's BankReconciliation to create the PE and link it to the bank transaction.

	BankReconciliation handles PE creation with FIFO allocation, exchange rates,
	and BT linkage — no need to duplicate that logic here.
	"""
	from erpnext.accounts.page.bank_reconciliation.bank_reconciliation import BankReconciliation

	bt_name = bank_transaction.get("name")
	bt_dict = _normalize_bank_transaction_dict(bank_transaction)

	BankReconciliation([bt_dict], invoices).reconcile()

	# Sync the in-memory object so downstream hooks see the reduced unallocated_amount.
	# BankReconciliation already set the PE status to "Reconciled" via BT save,
	# so erpnext's standard AutoBankReconciliation won't re-process paid invoices.
	bt = frappe.get_doc("Bank Transaction", bt_name)
	if isinstance(bank_transaction, dict):
		bank_transaction["unallocated_amount"] = bt.unallocated_amount
	else:
		bank_transaction.unallocated_amount = bt.unallocated_amount
