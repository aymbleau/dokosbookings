import frappe
from frappe import _
from frappe.model import data_fieldtypes

from bookings.ui.types import form_t
from bookings.ui.utils import ui_get_party


@frappe.whitelist()
def get_issue_details(issue_id=None):
	if frappe.db.exists("Issue", issue_id):
		issue = frappe.get_cached_doc("Issue", issue_id)
	else:
		issue_id = None
		issue = {}

	return {
		"data": {key: issue.get(key) for key in _get_allowed_fields()},
		"form": _get_form(issue_id=issue_id),
	}

@frappe.whitelist()
def get_comments_list(issue_id):
	from frappe.website.utils import get_comment_list
	if not frappe.db.exists("Issue", issue_id):
		return []

	return get_comment_list(
			"Issue", issue_id
		)


@frappe.whitelist()
def get_ticket_details(issue_id):
	if not frappe.db.exists("Issue", issue_id):
		return {}

	else:
		return frappe.db.get_value("Issue", issue_id, "status", as_dict=True)


def _get_allowed_fields():
	return [
		df.get("fieldname")
		for df in _get_form()["fields"]
		if df.get("fieldtype") in data_fieldtypes and df.get("fieldname")
	]


@frappe.whitelist()
def create_issue(**data):
	customer = ui_get_party() or {}

	issue = frappe.new_doc("Issue")
	issue.customer = customer.get("name")
	issue.via_customer_portal = True
	allowed_fields = _get_allowed_fields()
	for key, value in data.items():
		if value is not None and key in allowed_fields:
			issue.set(key, value)
	issue.save(ignore_permissions=True)

	return issue


def _get_form(issue_id=None) -> form_t:
	form_data = {
		"fields": [
			{
				"fieldname": "subject",
				"fieldtype": "Data",
				"required": True,
				"label": _("Subject"),
				"read_only": bool(issue_id),
			},
			{
				"fieldname": "status",
				"fieldtype": "Select",
				"label": _("Status"),
				"default": "Open",
				"hidden": True,
			},
			{
				"fieldtype": "Section Break",
			},
			{
				"fieldname": "description",
				"fieldtype": "Text Editor",
				"label": _("Description"),
				"read_only": bool(issue_id),
				"required": True,
			},
		],
		"buttons": {
					"save": _("Save"),
					"reset": _("Cancel"),
				},
		"endpoints": {
			"save": "bookings.ui.api.create_issue",
		},
	}

	if issue_id:
		form_data.update(
			{
				"read_only": True
			}
		)

	return form_data

