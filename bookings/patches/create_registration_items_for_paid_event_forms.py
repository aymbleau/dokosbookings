import frappe
from frappe import _
from frappe.utils import flt

from bookings.bookings.doctype.booking_resource.booking_resource import get_default_item_group
from bookings.bookings.utils.pricing import get_default_price_list

ITEM_CODE_MAX_LENGTH = 140


def execute():
	"""Give a Registration Item to the events that charge through a payment web form.

	Paid registration through a web form is retired for events (dokos/bookings#206): the
	Registration Item is the only paid flow. For each event whose registration web form has
	« Accept Payment » and which has no Registration Item, create a service Item priced at the
	registration amount and set it on the event. The web forms are not changed.
	"""
	if not frappe.db.has_column("Web Form", "accept_payment"):
		return  # payments app not installed: no payment web forms
	if not frappe.db.has_column("Event", "registration_item_code"):
		return

	paid_forms = frappe.get_all(
		"Web Form",
		filters={"accept_payment": 1, "doc_type": "Event Registration"},
		fields=["name", "amount", "amount_based_on_field"],
	)
	if not paid_forms:
		return
	forms = {form.name: form for form in paid_forms}

	events = frappe.get_all(
		"Event",
		filters={"registration_form": ("in", list(forms)), "registration_item_code": ("is", "not set")},
		fields=["name", "subject", "registration_form", "registration_amount"],
		order_by="name asc",
	)
	for event in events:
		set_registration_item(event, forms[event.registration_form])


def set_registration_item(event, web_form):
	amount = get_registration_amount(event, web_form)
	if amount <= 0:
		print(f"Event {event.name}: no registration amount, no Registration Item created")
		return

	try:
		frappe.db.savepoint("registration_item")
		item_code, created = get_or_make_item(event, amount)
		frappe.db.set_value("Event", event.name, "registration_item_code", item_code, update_modified=False)
		frappe.get_doc("Event", event.name).add_comment(
			"Info",
			_("Registration Item {0} set by the migration of the paid registration web form {1}.").format(
				item_code, event.registration_form
			),
		)
	except Exception:
		frappe.db.rollback(save_point="registration_item")
		frappe.log_error(title=f"Registration Item not created for Event {event.name}")
		print(f"Event {event.name}: Registration Item not created, see the Error Log")
		return

	action = "created" if created else "reused"
	print(f"Event {event.name}: Registration Item {item_code} ({action}, {amount}) set")


def get_registration_amount(event, web_form) -> float:
	"""The amount the payment web form charged per registration."""
	if web_form.amount_based_on_field:
		return flt(event.registration_amount)
	return flt(web_form.amount) or flt(event.registration_amount)


def get_item_code(event) -> str:
	"""Unique per event and stable across runs, so a rerun finds the Item it created."""
	suffix = f" ({event.name})"
	title = (event.subject or _("Event registration")).strip()
	return title[: ITEM_CODE_MAX_LENGTH - len(suffix)] + suffix


def get_or_make_item(event, amount: float) -> tuple[str, bool]:
	item_code = get_item_code(event)
	if frappe.db.exists("Item", item_code):
		return item_code, False

	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": item_code,
			"item_name": (event.subject or item_code)[:ITEM_CODE_MAX_LENGTH],
			"description": _("Registration to the event {0}").format(event.subject or event.name),
			"item_group": get_item_group(),
			"stock_uom": get_uom(),
			"is_stock_item": 0,
			"is_sales_item": 1,
			"is_purchase_item": 0,
			"include_item_in_manufacturing": 0,
		}
	)
	item.insert(ignore_permissions=True)

	frappe.get_doc(
		{
			"doctype": "Item Price",
			"item_code": item.name,
			"price_list": get_default_price_list(),
			"selling": 1,
			"price_list_rate": amount,
		}
	).insert(ignore_permissions=True)
	return item.name, True


def get_item_group() -> str:
	if item_group := get_default_item_group():
		return item_group
	for name in (_("Services"), "Services"):
		if frappe.db.exists("Item Group", {"name": name, "is_group": 0}):
			return name
	return frappe.db.get_value("Item Group", {"is_group": 0}, "name", order_by="lft asc")


def get_uom() -> str:
	if uom := frappe.db.get_single_value("Stock Settings", "stock_uom"):
		return uom
	for name in (_("Unit"), "Unit", "Nos"):
		if frappe.db.exists("UOM", name):
			return name
	return frappe.db.get_value("UOM", {"enabled": 1}, "name")
