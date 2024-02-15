import click

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def after_install():
	add_custom_fields()
	frappe.db.set_value("Workspace", "Venue", "is_hidden", 1)


def after_migrate():
	add_custom_fields()
	add_property_setters()


def add_custom_fields():
	click.secho("* Adding Bookings Custom Fields")
	custom_fields = get_custom_fields()
	create_custom_fields(custom_fields)


def get_custom_fields():
	return {
		"Quotation": [
			{
				"fieldname": "booking_contract_accepted_user",
				"fieldtype": "Link",
				"label": "Booking Contract Accepted by User",
				"hidden": 0,
				"options": "User",
				"print_hide": 1,
				"read_only": 1,
				"insert_after": "territory",
				"translatable": 0,
			},
			{
				"fieldname": "booking_contract_accepted_datetime",
				"fieldtype": "Datetime",
				"label": "Booking Contract Acceptance Date/Time",
				"read_only": 1,
				"hidden": 0,
				"print_hide": 1,
				"insert_after": "booking_contract_accepted_user",
				"translatable": 0,
			},
		],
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
			{
				"fieldname": "booking_deposit",
				"fieldtype": "Link",
				"label": "Booking Deposit",
				"hidden": 0,
				"options": "Booking Deposit",
				"print_hide": 1,
				"insert_after": "booking_contract",
				"translatable": 0,
			},
		],
		"Sales Invoice": [
			{
				"fieldname": "booking_contract",
				"fieldtype": "Link",
				"label": "Booking Contract",
				"read_only": 1,
				"hidden": 0,
				"options": "Booking Contract",
				"print_hide": 1,
				"insert_after": "subscription",
				"translatable": 0,
			},
			{
				"fieldname": "booking_deposit",
				"fieldtype": "Link",
				"label": "Booking Deposit",
				"hidden": 0,
				"options": "Booking Deposit",
				"print_hide": 1,
				"insert_after": "booking_contract",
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
		"Company": [
			{
				"fieldname": "booking_deposit_account",
				"fieldtype": "Link",
				"options": "Account",
				"label": "Booking Deposit Account",
				"insert_after": "asset_received_but_not_billed",
			}
		],
	}


def add_property_setters():
	for fieldname in ["enable_item_booking", "simultaneous_bookings_allowed"]:
		frappe.make_property_setter(
			dict(
				doctype="Item",
				doctype_or_field="DocField",
				fieldname=fieldname,
				property="read_only",
				value=1,
				property_type="Check",
			),
			validate_fields_for_doctype=False,
			is_system_generated=True
		)