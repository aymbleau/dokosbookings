import frappe

from bookings.controllers.event_registration import add_event_field_to_registration_form


def execute():
	"""Registration web forms saved before the Web Form hook existed may lack the `event` field."""
	for name in frappe.get_all("Web Form", filters={"doc_type": "Event Registration"}, pluck="name"):
		web_form = frappe.get_doc("Web Form", name)
		row_count = len(web_form.web_form_fields)
		add_event_field_to_registration_form(web_form)
		if len(web_form.web_form_fields) > row_count:
			# Insert the row only: a full save would run unrelated Web Form validations during migrate
			web_form.web_form_fields[-1].db_insert()
			web_form.clear_cache()
