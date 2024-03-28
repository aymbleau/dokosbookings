import click
import frappe

from bookings.install import get_custom_fields


def before_uninstall():
	drop_custom_fields()


def drop_custom_fields():
	click.secho("* Removing Bookings custom fields")
	custom_fields = get_custom_fields()

	for dt, fields in custom_fields.items():
		for field in fields:
			if name := frappe.db.exists("Custom Field", {"fieldname": field["fieldname"], "dt": dt}):
				frappe.delete_doc("Custom Field", name)
