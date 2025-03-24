import frappe


@frappe.whitelist()
def upload_file():

	from frappe.handler import upload_file as _upload_file

	file_name: str = frappe.form_dict.file_name or ""  # type: ignore
	if frappe.request.files and "file" in frappe.request.files:
		file_name = frappe.request.files["file"].filename  # type: ignore

	frappe.form_dict.file_name = file_name
	frappe.form_dict.is_private = True
	frappe.form_dict.file_url = "/private/files/" + file_name

	if frappe.request.files and "file" in frappe.request.files:
		frappe.request.files["file"].filename = file_name

	return _upload_file()
