import frappe
from frappe.desk.reportview import validate_args
from frappe.utils import get_url

from bookings.bookings.doctype.booking_document_template.booking_document_template import (
	get_applicable_templates,
)
from bookings.ui.api_handlers.documents import (
	get_last_document_for_template,
	get_portal_document_status,
)
from bookings.ui.api_handlers.members import bookings_has_org_permission
from bookings.ui.types import doctype_list_config_t
from bookings.ui.utils import get_print_url, ui_get_party


@frappe.whitelist()
def get_list(
	doctype,
	fields=None,
	filters=None,
	# group_by=None,
	# order_by=None,
	limit_start=None,
	limit_page_length=20,
	parent=None,
	debug: bool = False,
	as_dict: bool = True,
	or_filters=None,
	**extras,
):
	"""Return a list of records by filters, fields, ordering and limit.

	:param doctype: DocType of the data to be queried
	:param fields: fields to be returned. Default is `name`
	:param filters: filter list by this dict
	:param order_by: Order by this fieldname
	:param limit_start: Start at this index
	:param limit_page_length: Number of records to be returned (default 20)"""
	if frappe.session.user == "Guest":
		config = None
	else:
		config = _get_user_list_config(doctype)

	if frappe.is_table(doctype) or not config:
		return []

	if only_for := config.get("only_for"):
		frappe.only_for(only_for)

	order_by = config.get("order_by") or None
	fields = config.get("fields") or ["name"]
	filters = {**(filters or {}), **(config.get("filters") or {})}
	or_filters = {**(or_filters or {}), **(config.get("or_filters") or {})}

	args = frappe._dict(
		doctype=doctype,
		parent_doctype=parent,
		fields=fields,
		filters=filters,
		or_filters=or_filters,
		# group_by=group_by,
		order_by=order_by,
		limit_start=limit_start,
		limit_page_length=limit_page_length,
		debug=debug,
		as_list=not as_dict,
	)

	validate_args(args)

	out = frappe.get_all(**args)

	if postprocess := config.get("postprocess"):
		if not isinstance(postprocess, list):
			postprocess = [postprocess]
		for p in postprocess:
			p(doctype, out)

	return out


def _get_user_list_config(doctype: str) -> doctype_list_config_t | None:
	customer_name = ui_get_party().name

	extra_tx_filters = {}
	if not bookings_has_org_permission("p_read_all_invoices"):
		extra_tx_filters["owner"] = frappe.session.user

	if doctype == "Sales Invoice":
		return {
			"fields": [
				"currency",
				"grand_total",
				"name",
				"net_total",
				"posting_date",
				"status",
				"total_taxes_and_charges",
			],
			"filters": {
				"customer": customer_name,
				"docstatus": 1,
				**extra_tx_filters,
			},
			"order_by": "name desc",
			"postprocess": _postprocess_add_print_url,
		}
	elif doctype == "Sales Order":
		return {
			"fields": [
				"currency",
				"grand_total",
				"name",
				"net_total",
				"status",
				"total_taxes_and_charges",
				"transaction_date",
				"billing_status",
			],
			"filters": {
				"customer": customer_name,
				"docstatus": 1,
				**extra_tx_filters,
			},
			"order_by": "name desc",
			"postprocess": _postprocess_add_print_url,
		}
	elif doctype == "Quotation":
		return {
			"fields": [
				"currency",
				"grand_total",
				"name",
				"net_total",
				"status",
				"total_taxes_and_charges",
				"transaction_date",
				"valid_till",
			],
			"filters": {
				"quotation_to": "Customer",
				"party_name": customer_name,
				"docstatus": 1,
				"status": ("in", ("Open", "Partially Ordered", "Ordered")),
				**extra_tx_filters,
			},
			"order_by": "name desc",
			"postprocess": _postprocess_add_print_url,
		}
	elif doctype == "Booking Contract":
		return {
			"fields": [
				"contract_end_date",
				"contract_start_date",
				"contract_type",
				"customer",
				"name",
				"print_format",
				"signatory",
				"signature_datetime",
				"status",
				"termination_requested",
			],
			"filters": {
				"customer": customer_name,
				"docstatus": 1,
				"status": ("in", ("Pending", "Pending Signature", "Active", "Amended", "Terminated")),
				**extra_tx_filters,
			},
			"order_by": "name desc",
			"postprocess": [
				_postprocess_add_print_url,
				_postprocess_add_sign_url,
				_postprocess_add_can_sign,
				_postprocess_add_contract_billing,
				_postprocess_add_contract_type_icon,
			],
		}
	elif doctype == "Subscription":
		return {
			"fields": [
				"cancellation_date",
				"currency",
				"current_invoice_end",
				"grand_total",
				"name",
				"recurrence_period",
				"status",
			],
			"filters": {
				"customer": customer_name,
				# Contract subscriptions are shown and terminated through their contract
				"booking_contract": ("is", "not set"),
				"status": ("not in", ("Cancelled", "Cancelled and billable")),
				**extra_tx_filters,
			},
			"order_by": "creation desc",
			"postprocess": _postprocess_add_subscription_details,
		}
	elif doctype == "Issue":
		return {
			"fields": ["subject", "status", "description", "creation", "name"],
			"or_filters": {
				"customer": customer_name,
				"owner": frappe.session.user,
			},
			"order_by": "creation desc",
		}
	elif doctype == "Resource Booking":
		or_filters = {"user": frappe.session.user}
		if customer_name:
			or_filters["party_name"] = customer_name
		return {
			"fields": ["name", "booking_resource", "status", "starts_on", "ends_on"],
			"or_filters": or_filters,
			"order_by": "starts_on desc",
			"postprocess": _postprocess_add_resource_label,
		}
	elif doctype == "Booking Document Template":
		return {
			"fields": ["template_title", "description", "name"],
			"filters": {
				"published": 1,
				"name": ["in", get_applicable_templates(frappe.session.user, ui_get_party()) or [""]],
			},
			"order_by": "creation desc",
			"postprocess": [_postprocess_add_status_and_due_date],
		}


def _postprocess_add_print_url(doctype: str, docs: list[dict]):
	for doc in docs:
		doc["doctype"] = doctype
		doc["print_url"] = get_print_url(doctype, doc)


def _postprocess_add_sign_url(doctype: str, docs: list[dict]):
	for doc in docs:
		if doc["status"] not in ("Pending", "Pending Signature"):
			continue

		webform_route = frappe.db.get_value("Web Form", dict(published=1, doc_type=doctype), "route")
		if not webform_route:
			continue

		redirect_url = get_url(f"/{webform_route}/{doc['name']}/edit")
		doc["sign_url"] = redirect_url


def _postprocess_add_can_sign(doctype: str, docs: list[dict]):
	"""Tell the portal whether the current user is the one allowed to sign each pending contract.

	Same rule as `sign_contract`, so the portal only offers the signature it would accept.
	"""
	for doc in docs:
		doc["can_sign"] = False
		if doc["status"] not in ("Pending", "Pending Signature"):
			continue

		doc["can_sign"] = bool(frappe.get_doc(doctype, doc["name"]).has_webform_permission())


def _postprocess_add_contract_billing(doctype: str, docs: list[dict]):
	contract_names = [doc["name"] for doc in docs]
	if not contract_names:
		return

	# An amendment's subscription stays linked to the original contract (#189)
	original_contracts = dict(
		frappe.get_all(
			"Booking Contract",
			filters={"name": ("in", contract_names), "amended_contract": ("is", "set")},
			fields=["name", "amended_contract"],
			as_list=True,
		)
	)

	billing_by_contract = {}
	for subscription in frappe.get_all(
		"Subscription",
		filters={
			"booking_contract": ("in", [*contract_names, *original_contracts.values()]),
			"status": ("not in", ("Cancelled", "Cancelled and billable")),
		},
		fields=["booking_contract", "grand_total", "currency", "recurrence_period"],
		order_by="creation asc",
	):
		billing_by_contract[subscription.booking_contract] = subscription

	for doc in docs:
		contract = original_contracts.get(doc["name"], doc["name"])
		if billing := billing_by_contract.get(contract):
			doc.update(billing)


def _postprocess_add_contract_type_icon(doctype: str, docs: list[dict]):
	contract_types = {doc["contract_type"] for doc in docs if doc.get("contract_type")}
	if not contract_types:
		return

	icons = dict(
		frappe.get_all(
			"Booking Contract Type",
			filters={"name": ("in", list(contract_types))},
			fields=["name", "icon"],
			as_list=True,
		)
	)
	# Every type starts on the field default, so only a deliberately chosen icon is shown
	default_icon = frappe.get_meta("Booking Contract Type").get_field("icon").default
	for doc in docs:
		icon = icons.get(doc.get("contract_type"))
		doc["icon"] = icon if icon != default_icon else None


def _postprocess_add_subscription_details(doctype: str, docs: list[dict]):
	for doc in docs:
		subscription = frappe.get_doc("Subscription", doc["name"])
		doc["title"] = ", ".join(
			plan.item_name or plan.item for plan in subscription.plans if plan.status != "Inactive"
		)
		if not subscription.cancellation_date:
			doc["next_invoice_date"] = subscription.get_next_invoice_date()


def _postprocess_add_resource_label(doctype: str, docs: list[dict]):
	resource_names = {doc.get("booking_resource") for doc in docs if doc.get("booking_resource")}
	if not resource_names:
		return
	labels = {
		r["name"]: r["label"]
		for r in frappe.get_all(
			"Booking Resource",
			filters={"name": ["in", list(resource_names)]},
			fields=["name", "label"],
		)
	}
	for doc in docs:
		doc["label"] = labels.get(doc.get("booking_resource"), "")


def _postprocess_add_status_and_due_date(doctype: str, docs: list[dict]):
	for doc in docs:
		last_document = get_last_document_for_template(doc)
		doc["status"] = get_portal_document_status(last_document)
		doc["validation_status"] = last_document.get("validation_status")
		doc["rejection_reason"] = last_document.get("rejection_reason")
		doc["expiration_date"] = last_document.get("expiration_date")
		doc["document_date"] = last_document.get("document_date")
		doc["document_name"] = last_document.get("name")
