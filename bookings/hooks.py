app_name = "bookings"
app_title = "Bookings"
app_publisher = "Dokos SAS"
app_description = "Bookings application for Dokos"
app_email = "hello@dokos.io"
app_license = "agpl-3.0"
required_apps = ["webshop", "blog"]

add_to_apps_screen = [
	{
		"name": "bookings",
		"logo": "/assets/bookings/images/logo_bookings.svg",
		"title": "Bookings",
		"route": "/app/bookings",
	},
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = "bookings.bundle.css"
# app_include_js = "/assets/bookings/js/bookings.js"

# include js, css files in header of web template
web_include_css = "/assets/bookings/css/bookings.css"
web_include_js = "portal.bundle.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "bookings/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Company": "public/js/company.js",
	"Contact": "public/js/contact.js",
	"Event": "public/js/event.js",
	"Google Calendar": "public/js/google_calendar.js",
	"Sales Order": "public/js/sales_order.js",
	"Quotation": "public/js/quotation.js",
	"Customer": "public/js/customer.js",
	"Subscription": "public/js/subscription.js",
}
doctype_list_js = {
	"Event": "public/js/event_list.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
doctype_calendar_js = {
	"Event": "public/js/event_calendar.js",
}
doctype_timeline_js = {
	"Quotation": "public/js/sales_booking_timeline.js",
	"Sales Order": "public/js/sales_booking_timeline.js",
	"Sales Invoice": "public/js/sales_booking_timeline.js",
}

calendars = [
	"Resource Booking",
]

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "bookings/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
importable_doctypes = ["Dashboard"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		"bookings.bookings.doctype.event_registration.event.event.get_event_registration_price",
		"bookings.bookings.doctype.booking_deposit.booking_deposit.get_deposit_print_details",
	],
}

# Installation
# ------------

after_install = "bookings.install.after_install"
after_migrate = "bookings.install.after_migrate"
setup_wizard_complete = ["bookings.install.set_booking_settings_defaults"]

# Uninstallation
# ------------

before_uninstall = "bookings.uninstall.before_uninstall"
# after_uninstall = "bookings.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "bookings.utils.before_app_install"
# after_app_install = "bookings.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "bookings.utils.before_app_uninstall"
# after_app_uninstall = "bookings.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "bookings.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Portal members in Raven (see bookings.controllers.raven)
permission_query_conditions = {
	"Raven User": "bookings.controllers.raven.raven_user_query_conditions",
}

has_permission = {
	"Raven Workspace": "bookings.controllers.raven.workspace_has_permission",
	"Raven Workspace Member": "bookings.controllers.raven.workspace_member_has_permission",
	"Raven Channel": "bookings.controllers.raven.channel_has_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"Sales Order": "bookings.controllers.sales_order.BookingSalesOrder",
	"Sales Invoice": "bookings.controllers.sales_invoice.BookingSalesInvoice",
	"Website Item": "bookings.controllers.website_item.BookingWebsiteItem",
	"Event": "bookings.bookings.doctype.event_registration.event.event.DokosEvent",
	"Quotation": "bookings.controllers.quotation.BookingQuotation",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Customer": {
		"after_insert": "bookings.overrides.customer.grant_initial_portal_users",
	},
	"User": {
		"validate": "bookings.controllers.raven.on_user_validate",
	},
	"Web Form": {
		"before_validate": "bookings.controllers.event_registration.add_event_field_to_registration_form",
	},
	"Raven User": {
		"after_insert": "bookings.controllers.raven.on_raven_user_update",
		"on_update": "bookings.controllers.raven.on_raven_user_update",
	},
	"Subscription": {
		"before_insert": "bookings.bookings.doctype.booking_contract.booking_contract.before_subscription_insert",
		"after_insert": "bookings.bookings.doctype.booking_contract.booking_contract.after_subscription_insert",
		"validate": [
			"bookings.bookings.doctype.booking_contract.booking_contract.on_subscription_validation",
			"bookings.controllers.subscription.set_booked_places",
		],
		"on_process": "bookings.bookings.doctype.booking_credit.booking_credit.automatic_booking_credit_allocation",
		"after_mapping": "bookings.controllers.subscription.after_subscription_mapping",
	},
	"Sales Order": {
		"validate": [
			"bookings.controllers.sales_order.on_transaction_validation",
		],
		"on_submit": [
			"bookings.controllers.event_registration.on_transaction_submit",
		],
	},
	"Quotation": {
		"before_validate": [
			"bookings.controllers.quotation.update_item_bookings",
		],
		"validate": [
			"bookings.controllers.quotation.on_transaction_validation",
		],
		"on_submit": [
			"bookings.controllers.event_registration.on_transaction_submit",
		],
		"on_trash": "bookings.bookings.doctype.resource_booking.resource_booking.delete_linked_resource_bookings",
	},
	"Sales Invoice": {
		"on_submit": [
			"bookings.controllers.event_registration.on_transaction_submit",
			"bookings.bookings.doctype.booking_credit.booking_credit.add_booking_credits",
		],
	},
	"Resource Booking": {
		"validate": [
			"bookings.controllers.resource_booking.set_link_to_resource",
		],
		"after_insert": "bookings.bookings.doctype.resource_booking.resource_booking.insert_event_in_google_calendar",
		"on_update": [
			"bookings.bookings.doctype.resource_booking.resource_booking.update_event_in_google_calendar",
			"bookings.bookings.doctype.booking_credit_usage.booking_credit_usage.add_booking_credit_usage",
			"bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.item_booking_on_update",
		],
		"on_trash": [
			"bookings.bookings.doctype.resource_booking.resource_booking.delete_event_in_google_calendar",
			"bookings.bookings.doctype.booking_credit_usage.booking_credit_usage.cancel_booking_credit_usage",
		],
	},
	"Event": {
		"on_update": [
			"bookings.controllers.event.on_event_update",
			"bookings.bookings.doctype.resource_booking.resource_booking.move_booking_with_event",
		]
	},
	"LMS Certificate": {
		"after_insert": "bookings.bookings.doctype.booking_badge.booking_badge.grant_badge_from_lms_certificate",
	},
	"Google Calendar": {
		"on_update": "bookings.bookings.doctype.resource_booking.resource_booking.register_google_calendar_resource",
		"on_trash": "bookings.bookings.doctype.resource_booking.resource_booking.register_google_calendar_resource",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"all": [
		"bookings.bookings.doctype.resource_booking.resource_booking.clear_draft_bookings",
	],
	"hourly": [
		"bookings.bookings.doctype.neop_integration_settings.api.job.sync",
		"bookings.bookings.doctype.booking_settings.booking_settings.send_weekly_event_digest",
	],
	"daily": [
		"bookings.bookings.doctype.booking_badge.booking_badge.set_status_for_badges",
		"bookings.bookings.doctype.booking_contract.booking_contract.update_contracts_status",
		"bookings.bookings.doctype.booking_credit.booking_credit.process_expired_booking_credits",
		"bookings.bookings.doctype.booking_document.booking_document.set_documents_statuses",
	],
}

# Testing
# -------

# before_tests = "bookings.install.before_tests"

# Overriding Methods
# ------------------------------

override_whitelisted_methods = {
	"webshop.webshop.shopping_cart.booking.book_new_slot": "bookings.ui.api_handlers.book.book_new_slot"
}

# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
override_doctype_dashboards = {
	"User": "bookings.controllers.user.get_dashboard_data",
	"Event": "bookings.overrides.event.get_dashboard_data",
	"Item": "bookings.overrides.item.get_dashboard_data",
	"Customer": "bookings.overrides.customer.get_dashboard_data",
}


override_cart_quotation_context = "bookings.controllers.cart.override_cart_quotation_context"

on_cart_item_removal = [
	"bookings.controllers.quotation.on_cart_item_removal",
	"bookings.controllers.event_registration.on_cart_item_removal",
	"bookings.controllers.resource_booking.on_cart_item_removal",
]
on_cart_item_update = [
	"bookings.controllers.quotation.on_cart_item_update",
	"bookings.controllers.event_registration.on_cart_item_update",
]

# exempt linked doctypes from being automatically cancelled
#
# A deposit outlives its order and contract: an amended order takes it over, and money held is refunded, not cancelled
auto_cancel_exempted_doctypes = ["Booking Deposit"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["bookings.utils.before_request"]
# after_request = ["bookings.utils.after_request"]
# Job Events
# ----------
# before_job = ["bookings.utils.before_job"]
# after_job = ["bookings.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"bookings.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

get_availability = "bookings.bookings.utils.calendar.get_availability"

gcalendar_integrations = {
	"Resource Booking": "bookings.bookings.doctype.resource_booking.resource_booking.ResourceBookingGCalSync",
}

auto_reconciliation_methods = [
	"bookings.controllers.auto_reconciliation.reconcile_booking_contracts",
]


website_route_rules = [
	{"from_route": "/bookings-ui", "to_route": "bookings_ui"},
	{"from_route": "/bookings-ui/<path:app_path>", "to_route": "bookings_ui"},
	{"from_route": "/bookings", "to_route": "Resource Booking"},
]

update_website_context = "bookings.ui.context.update_website_context"

bookings_ui_get_extra_fields = "bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.bookings_ui_get_extra_fields"
