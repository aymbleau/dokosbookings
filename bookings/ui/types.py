from collections.abc import Callable
from typing import Any, Literal, NotRequired, TypedDict


class event_t(TypedDict):
	id: str
	subject: str
	description: str
	starts_on: str
	ends_on: str
	image: str
	# Populated by get_event only; absent in list_events responses
	venue: NotRequired[Any]
	category_label: str
	venue_label: str
	registration_item: Any
	liked_by_me: bool
	registered_by_me: bool
	attachments: NotRequired[list[Any]]
	status: Literal["Confirmed", "Not Confirmed", "Open", "Closed", "Completed", "Cancelled"]


class credit_conversion_t(TypedDict):
	booking_resource: str
	uom: str
	credits: str


class credit_type_t(TypedDict):
	id: str
	conversion_table: list[credit_conversion_t]
	credits: int
	image: str
	item: str
	label: str
	uom: str
	validity: int | None
	website_item: str
	route: str
	formatted_price: str


class form_field_t(TypedDict, total=False):
	fieldname: str
	fieldtype: str
	required: bool
	label: str
	default: Any
	options: Any
	autocomplete: str


class form_t(TypedDict):
	fields: list[form_field_t]
	buttons: dict[str, str]
	endpoints: dict[str, str]


class option_t(TypedDict):
	value: str
	label: str


class item_info_t(TypedDict):
	item_code: str
	minimum_price: tuple[float, str]
	maximum_price: tuple[float, str]


_Postprocess = Callable[[str, list[dict]], None]


class doctype_list_config_t(TypedDict, total=False):
	filters: dict
	or_filters: dict
	fields: list[str]
	only_for: list[str]
	order_by: str
	postprocess: _Postprocess | list[_Postprocess]
