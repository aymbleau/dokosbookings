import click
import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint

from bookings.bookings.doctype.resource_booking.resource_booking import get_item_calendar


def after_install():
	add_custom_fields()
	frappe.db.set_value("Workspace", "Venue", "is_hidden", 1)
	convert_items_to_resources()
	set_venue_settings_defaults()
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
	__ = _("Registration Item")
	__ = _("Venue")
	__ = _("Category")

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
		**{
			dt: [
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
			for dt in ["Quotation Item", "Sales Order Item", "Sales Invoice Item"]
			if not frappe.db.field_exists(dt, "event_registration")
		},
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
		],
		"Google Calendar": [
			{
				"allow_in_quick_entry": 1,
				"depends_on": "eval:doc.reference_document=='Resource Booking'&&doc.__islocal",
				"mandatory_depends_on": "eval:doc.reference_document=='Resource Booking'&&doc.__islocal",
				"fieldname": "booking_item_code",
				"fieldtype": "Link",
				"options": "Item",
				"label": "Item",
				"insert_after": "reference_document",
				"no_copy": 1,
				"print_hide": 1,
			},
		],
		"Item": [
			{
				"default": "0",
				"fieldname": "enable_item_booking",
				"fieldtype": "Check",
				"label": "Enable Resource Booking",
				"read_only": 1,
				"insert_after": "has_variants",
			},
			{
				"default": "1",
				"depends_on": "eval:doc.enable_item_booking",
				"fieldname": "simultaneous_bookings_allowed",
				"fieldtype": "Int",
				"label": "Simultaneous bookings allowed",
				"print_hide": 1,
				"insert_after": "enable_item_booking",
			},
			{
				"collapsible": 1,
				"depends_on": "eval:doc.enable_item_booking",
				"fieldname": "calendar_section",
				"fieldtype": "Tab Break",
				"label": "Calendar",
				"insert_after": "column_break_127",
			},
			{
				"description": "Used for item bookings synchronization with Google Calendar",
				"fieldname": "google_calendar",
				"fieldtype": "Link",
				"label": "Google Calendar",
				"options": "Google Calendar",
				"insert_after": "calendar_section",
			},
			{
				"fieldname": "calendar_color",
				"fieldtype": "Color",
				"label": "Calendar color",
				"insert_after": "google_calendar",
			},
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
			is_system_generated=True,
		)

	for ps in PROPERTY_SETTERS:
		assert ps["name"], "Property Setter name is required"
		frappe.delete_doc_if_exists("Property Setter", ps["name"])

		doc = frappe.new_doc("Property Setter")
		doc.is_system_generated = True
		doc.module = "Bookings"
		doc.update(ps)
		doc.insert()


def convert_items_to_resources():
	if frappe.get_all("Booking Resource"):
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
			calendar = get_item_calendar(item.name, price.uom)
			if calendar.get("name"):
				price.calendar = calendar.get("name")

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


def set_venue_settings_defaults():
	try:
		venue_settings = frappe.get_single("Venue Settings")
		if not venue_settings.get("minute_uom") and frappe.db.exists("UOM", "Minute"):
			venue_settings.db_set("minute_uom", "Minute")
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
