app_name = "bookings"
app_title = "Bookings"
app_publisher = "Dokos SAS"
app_description = "Bookings application for Dokos"
app_email = "hello@dokos.io"
app_license = "agpl-3.0"
required_apps = ["dokos/webshop"]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = "bookings.bundle.css"
# app_include_js = "/assets/bookings/js/bookings.js"

# include js, css files in header of web template
web_include_css = "/assets/bookings/css/bookings.css"
# web_include_js = "/assets/bookings/js/bookings.js"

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
	"Item": "public/js/item.js",
	"Event": "public/js/event.js",
	"Item Booking": "public/js/item_booking.js",
}
doctype_list_js = {
	"Event": "public/js/event_list.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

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

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "bookings.utils.jinja_methods",
# 	"filters": "bookings.utils.jinja_filters"
# }

# Installation
# ------------

after_install = "bookings.install.after_install"
after_migrate = "bookings.install.after_migrate"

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

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"Sales Order": "bookings.controllers.sales_order.BookingSalesOrder",
	"Sales Invoice": "bookings.controllers.sales_invoice.BookingSalesInvoice",
	"Website Item": "bookings.controllers.website_item.BookingWebsiteItem",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Subscription": {
		"before_insert": "bookings.bookings.doctype.booking_contract.booking_contract.before_subscription_insert",
		"validate": "bookings.bookings.doctype.booking_contract.booking_contract.on_subscription_validation",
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
		"validate": [
			"bookings.controllers.quotation.on_transaction_validation",
		],
		"on_submit": [
			"bookings.controllers.event_registration.on_transaction_submit",
		],
	},
	"Sales Invoice": {
		"on_submit": [
			"bookings.controllers.event_registration.on_transaction_submit",
		],
	},
	"Item Booking": {
		"before_insert": "bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.item_booking_before_insert",
		"validate": "bookings.controllers.item_booking.set_link_to_resource",
		"on_update": "bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.item_booking_on_update",
	},
	"Event": {
		"on_update": "bookings.controllers.event.on_event_update",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"all": [
		"bookings.bookings.doctype.resource_booking.resource_booking.clear_draft_bookings",
	],
	"cron": {
		"0 * * * *": [
			"bookings.bookings.doctype.booking_settings.booking_settings.send_weekly_event_digest"
		]
	},
	"hourly": [
		"bookings.bookings.doctype.neop_integration_settings.api.job.sync",
	],
	"daily": [
		"bookings.bookings.doctype.booking_badge.booking_badge.set_status_for_badges",
		"bookings.bookings.doctype.booking_contract.booking_contract.update_contracts_status",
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
override_doctype_dashboards = {"User": "bookings.controllers.user.get_dashboard_data"}


override_cart_quotation_context = "bookings.controllers.cart.override_cart_quotation_context"

on_cart_item_removal = [
	"bookings.controllers.quotation.on_cart_item_removal",
	"bookings.controllers.event_registration.on_cart_item_removal",
	"bookings.controllers.item_booking.on_cart_item_removal",
]
on_cart_item_update = [
	"bookings.controllers.quotation.on_cart_item_update",
	"bookings.controllers.event_registration.on_cart_item_update",
]

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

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

get_item_booking_calendar = "bookings.bookings.utils.calendar.get_item_booking_calendar"

before_tests = "erpnext.setup.utils.before_tests"

website_route_rules = [
	{"from_route": "/bookings-ui", "to_route": "bookings_ui"},
	{"from_route": "/bookings-ui/<path:app_path>", "to_route": "bookings_ui"},
	{"from_route": "/bookings", "to_route": "Item Booking"},
]

update_website_context = "bookings.ui.context.update_website_context"

bookings_ui_get_extra_fields = "bookings.bookings.doctype.neop_integration_settings.neop_integration_settings.bookings_ui_get_extra_fields"
