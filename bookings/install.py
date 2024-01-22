import click
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def after_install():
	add_custom_fields()


def after_migrate():
	add_custom_fields()


def add_custom_fields():
	click.secho("* Adding Bookings Custom Fields")
	custom_fields = get_custom_fields()
	create_custom_fields(custom_fields)


def get_custom_fields():
	return {
		"Sales Order": [
			{
				"fieldname": "booking_contract",
				"fieldtype": "Link",
				"label": "Booking Contract",
				"read_only": 1,
				"hidden": 0,
				"options": "Booking Contract",
				"print_hide": 1,
				"insert_after": "external_reference",
				"translatable": 0,
			},
		],
		"Website Item": [
			{
				"fieldname": "booking_resource",
				"fieldtype": "Link",
				"label": "Booking Resource",
				"read_only": 1,
				"hidden": 1,
				"options": "Booking Resource",
				"print_hide": 1,
				"insert_after": "enabled_booking_uom",
			}
		],
		"Subscription": [
			{
				"fieldname": "booking_contract",
				"fieldtype": "Link",
				"label": "Booking Contract",
				"read_only": 1,
				"options": "Booking Contract",
				"print_hide": 1,
				"insert_after": "terms_and_conditions",
			}
		],
	}
