import click
import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint

from bookings.bookings.doctype.resource_booking.resource_booking import get_availability


def after_install():
	add_custom_fields()
	frappe.db.set_value("Workspace", "Venue", "is_hidden", 1)
	convert_items_to_resources()
	set_booking_settings_defaults()
	add_website_navbar_link()


def after_migrate():
	add_custom_fields()
	add_property_setters()


def add_custom_fields():
	click.secho("* Adding Bookings custom fields")
	custom_fields = get_custom_fields()
	create_custom_fields(custom_fields)


# Insert property setters
# For translations
__ = _("Please edit it from the associated Booking Resource")

PROPERTY_SETTERS = [
	{
		"name": "Event Registration-payment_section-hidden",
		"doc_type": "Event Registration",
		"doctype_or_field": "DocField",
		"field_name": "payment_section",
		"property": "hidden",
		"value": "1",
	},
	{
		"name": "Event Registration-payment_section-hidden",
		"doc_type": "Event Registration",
		"doctype_or_field": "DocField",
		"field_name": "qty",
		"property": "hidden",
		"value": "1",
	},
	{
		"name": "Event Registration-payment_section-hidden",
		"doc_type": "Event Registration",
		"doctype_or_field": "DocField",
		"field_name": "customer",
		"property": "hidden",
		"value": "1",
	},
	{
		"name": "Website Item-route-read_only",
		"doc_type": "Website Item",
		"doctype_or_field": "DocField",
		"field_name": "route",
		"property": "read_only",
		"value": "1",
	},
	{
		"name": "Website Item-route-description",
		"doc_type": "Website Item",
		"doctype_or_field": "DocField",
		"field_name": "route",
		"property": "description",
		"value": "Please edit it from the associated Booking Resource",
	},
]


def get_custom_fields():
	# For translations
	__ = _("Booking Contract Accepted by User")
	__ = _("Booking Contract Acceptance Date/Time")
	__ = _("Booking Contract")
	__ = _("Booking Deposit")
	__ = _("Booking Resource")
	__ = _("Booking Deposit Account")
	__ = _("Event Registration")
	__ = _("Starts On")
	__ = _("Ends On")
	__ = _("Registration Item")
	__ = _("Venue")
	__ = _("Category")
	__ = _("Grants Badge Type")
	__ = _("Booking Credits")

	custom_fields = {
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
			},
			{
				# The tab must land last: anchoring it to a named field splits whichever tab
				# that field belongs to as soon as erpnext appends another one after it.
				"fieldname": "booking_credits_tab",
				"fieldtype": "Tab Break",
				"label": "Booking Credits",
				"insert_after": "append",
			},
			{
				"fieldname": "booking_credits_html",
				"fieldtype": "HTML",
				"label": "Booking Credits",
				"insert_after": "booking_credits_tab",
			},
		],
		"Subscription Plan Detail": [
			{
				"fieldname": "venue_section",
				"fieldtype": "Section Break",
				"label": "Venue Management",
				"insert_after": "description",
			},
			{
				"description": "Select a bookable item to book for the duration of the subscription",
				"fieldname": "booking_resource",
				"fieldtype": "Link",
				"label": "Booking Resource",
				"options": "Booking Resource",
				"insert_after": "venue_section",
			},
			{
				"description": "Select a bookable item to book for the duration of the subscription",
				"fieldname": "booked_item",
				"fieldtype": "Link",
				"label": "Booked Item",
				"options": "Item",
				"insert_after": "booking_resource",
				"fetch_from": "booking_resource.item",
				"hidden": 1,
			},
			{
				"description": "Each unit of the line quantity books one place on the resource",
				"fieldname": "booked_places",
				"fieldtype": "Int",
				"label": "Booked Places",
				"insert_after": "booked_item",
				"depends_on": "eval:doc.booking_resource",
				"read_only": 1,
				"no_copy": 1,
			},
		],
		"Company": [
			{
				"fieldname": "booking_deposit_account",
				"fieldtype": "Link",
				"options": "Account",
				"label": "Booking Deposit Account",
				"insert_after": "asset_received_but_not_billed",
			},
			{
				"description": "Income account for the part of a booking deposit kept at its closing",
				"fieldname": "booking_deposit_retention_account",
				"fieldtype": "Link",
				"options": "Account",
				"label": "Retained Deposit Account",
				"insert_after": "booking_deposit_account",
			},
		],
		"Event": [
			{
				"fieldname": "registration_item_code",
				"fieldtype": "Link",
				"options": "Item",
				"label": "Registration Item",
				"insert_after": "registration_form",
				"print_hide": 1,
			},
			{
				"fieldname": "venue",
				"fieldtype": "Link",
				"options": "Booking Venue",
				"label": "Venue",
				"insert_after": "description",
			},
			{
				"fieldname": "category",
				"fieldtype": "Link",
				"options": "Booking Event Category",
				"label": "Category",
				"insert_after": "venue",
			},
			{
				"description": "Attendees marked as present on this event will automatically receive this badge.",
				"fieldname": "grants_badge_type",
				"fieldtype": "Link",
				"options": "Booking Badge Type",
				"label": "Grants Badge Type",
				"insert_after": "category",
			},
		],
		"Google Calendar": [
			{
				"allow_in_quick_entry": 1,
				"depends_on": "eval:doc.reference_document=='Resource Booking'&&doc.__islocal",
				"mandatory_depends_on": "eval:doc.reference_document=='Resource Booking'&&doc.__islocal",
				"fieldname": "booking_resource",
				"fieldtype": "Link",
				"options": "Booking Resource",
				"label": "Booking Resource",
				"insert_after": "reference_document",
				"no_copy": 1,
				"print_hide": 1,
			},
		],
		"Item": [
			{
				"depends_on": "eval:doc.is_recurring_item",
				"fieldname": "venue_management_section",
				"fieldtype": "Section Break",
				"label": "Venue Management",
				"insert_after": "recurrence_periods",
			},
			{
				"description": "Select a bookable item to book for the duration of the subscription",
				"fieldname": "booked_item",
				"fieldtype": "Link",
				"label": "Booked Item",
				"options": "Item",
				"insert_after": "venue_management_section",
			},
		],
	}

	for dt in ["Quotation Item", "Sales Order Item", "Sales Invoice Item"]:
		dt_fields = []
		if not frappe.db.field_exists(dt, "event_registration"):
			dt_fields.extend(
				[
					{
						"fieldname": "item_booking_section",
						"fieldtype": "Section Break",
						"label": "Resource Booking",
						"insert_after": "additional_notes",
					},
					{
						"fieldname": "resource_booking",
						"fieldtype": "Link",
						"label": "Resource Booking",
						"options": "Resource Booking",
						"insert_after": "item_booking_section",
						"print_hide": 1,
					},
					{
						"fieldname": "event_registration",
						"fieldtype": "Link",
						"options": "Event Registration",
						"label": "Event Registration",
						"insert_after": "resource_booking",
						"print_hide": 0,
					},
				]
			)

		if not frappe.db.field_exists(dt, "booking_starts_on"):
			dt_fields.extend(
				[
					{
						"fieldname": "booking_cb",
						"fieldtype": "Column Break",
						"insert_after": "event_registration",
					},
					{
						"fieldname": "booking_starts_on",
						"fieldtype": "Datetime",
						"label": "Starts On",
						"insert_after": "booking_cb",
						"read_only": 1,
						"print_hide": 1,
						"fetch_from": "resource_booking.starts_on",
					},
					{
						"fieldname": "booking_ends_on",
						"fieldtype": "Datetime",
						"label": "Ends On",
						"insert_after": "booking_starts_on",
						"read_only": 1,
						"print_hide": 1,
						"fetch_from": "resource_booking.ends_on",
					},
				]
			)

		if dt_fields:
			if dt in custom_fields:
				custom_fields[dt].extend(dt_fields)
			else:
				custom_fields[dt] = dt_fields

	return custom_fields


def add_property_setters():
	for ps in PROPERTY_SETTERS:
		assert ps["name"], "Property Setter name is required"
		frappe.delete_doc_if_exists("Property Setter", ps["name"])

		doc = frappe.new_doc("Property Setter")
		doc.is_system_generated = True
		doc.module = "Bookings"
		doc.update(ps)
		doc.insert()


def set_booking_settings_defaults(args=None):
	try:
		booking_settings = frappe.get_single("Booking Settings")
		if not booking_settings.get("minute_uom") and frappe.db.exists("UOM", "Minute"):
			booking_settings.db_set("minute_uom", "Minute")
	except Exception:
		frappe.log_error()


def add_website_navbar_link():
	website_settings = frappe.get_doc("Website Settings")
	if website_settings.top_bar_items and len(website_settings.top_bar_items) > 1:
		return
	if website_settings.top_bar_items and website_settings.top_bar_items[0].url != "/all-products":
		return

	website_settings.append(
		"top_bar_items",
		{
			"label": _("Bookings"),
			"url": "/bookings-ui",
			"right": False,
		},
	)

	website_settings.save()


def convert_items_to_resources():
	if frappe.get_all("Booking Resource"):
		return

	if not frappe.db.has_column("Item", "enable_item_booking"):
		return

	webshop_settings = frappe.get_single("Webshop Settings")
	webshop_settings.flags.ignore_mandatory = True
	webshop_settings.save()

	resource_names = []
	for item in frappe.get_all(
		"Item",
		filters={"enable_item_booking": 1, "disabled": 0},
		fields=["name", "item_name", "item_group", "description", "stock_uom"],
	):
		booking_resource = frappe.new_doc("Booking Resource")
		booking_resource.item = item.name
		booking_resource.item_group = item.item_group
		booking_resource.description = item.description
		booking_resource.label = item.item_name if item.item_name.lower() not in resource_names else item.name
		booking_resource.simultaneous_bookings_allowed = cint(item.simultaneous_bookings_allowed) or 1

		if website_item_name := frappe.db.get_value("Website Item", dict(item_code=item.name)):
			website_item = frappe.get_doc("Website Item", website_item_name)
			booking_resource.website_item = website_item_name
			booking_resource.published = website_item.published
			booking_resource.image = website_item.website_image
			booking_resource.slideshow = website_item.slideshow
			booking_resource.label = website_item.web_item_name
			booking_resource.calendar_display = website_item.calendar_display
			booking_resource.html_description = website_item.web_long_description
			booking_resource.route = website_item.route

		booking_resource.grab_prices_from_price_list()
		for price in booking_resource.prices:
			if not price.uom:
				price.uom = website_item.stock_uom if website_item_name else item.stock_uom

		for price in booking_resource.prices:
			calendar = get_availability(item.name, price.uom)
			if calendar.get("name"):
				price.availability = calendar.get("name")

		if website_item_name:
			if enabled_uoms := [ebu.uom for ebu in website_item.enabled_booking_uom]:
				for price in booking_resource.prices:
					if price.uom not in enabled_uoms:
						booking_resource.remove(price)

		try:
			frappe.flags.no_uom_validation = True
			booking_resource.insert()
			resource_names.append(booking_resource.name.lower())
			frappe.flags.no_uom_validation = False
		except Exception:
			print(f"Item: {item.name}")
			print(frappe.get_traceback())
