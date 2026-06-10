import frappe

from bookings.bookings.doctype.booking_credit_type.booking_credit_type import BookingCreditType
from bookings.bookings.shopping_cart.product_info import get_product_info_for_website
from bookings.ui.types import credit_type_t
from bookings.ui.utils import ui_get_party


@frappe.whitelist(allow_guest=True)
def get_credit_types() -> dict[str, credit_type_t]:
	return {
		credit_type["id"]: credit_type
		for credit_type in filter(None, map(_get_credit_type, _get_available_credit_type_names()))
	}


@frappe.whitelist(allow_guest=True)
def get_credit_balance() -> dict[str, int]:
	from bookings.bookings.doctype.booking_credit.booking_credit import get_balance

	party = ui_get_party()
	if not party:
		return {}

	try:
		return get_balance(party.name, ignore_permissions=True)
	except TypeError:
		return get_balance(party.name)


def _get_credit_type(id: str) -> credit_type_t | None:
	doc: "BookingCreditType" = frappe.get_cached_doc("Booking Credit Type", id)  # type: ignore
	assert doc.name

	website_item = frappe.db.get_value(
		"Website Item",
		filters={"item_code": doc.item, "published": True},
		fieldname=["name", "route", "website_image"],
		as_dict=True,
	)
	if not website_item:
		return None

	product_info = get_product_info_for_website(doc.item, True) or {}
	formatted_price = ((product_info.get("product_info") or {}).get("price") or {}).get(
		"formatted_price_sales_uom"
	) or {}

	return {
		"id": doc.name,
		"conversion_table": doc.conversion_table,  # type: ignore
		"credits": doc.credits,
		"image": website_item.website_image or "",
		"item": doc.item,
		"label": doc.label,
		"uom": doc.uom,
		"validity": doc.validity,
		"website_item": website_item.name,
		"route": website_item.route,
		"formatted_price": formatted_price or "",
	}


def _get_available_credit_type_names():
	return frappe.get_all(
		"Booking Credit Type",
		filters=[
			["disabled", "=", 0],
		],
		pluck="name",
		order_by="name",
	)
