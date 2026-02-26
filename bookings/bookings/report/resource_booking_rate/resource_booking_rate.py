# Copyright (c) 2022, Dokos SAS and contributors
# For license information, please see license.txt

from collections import defaultdict
from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import flt, format_date, get_datetime, getdate
from frappe.utils.dateutils import get_dates_from_timegrain

ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def execute(filters=None):
	data, chart = get_data(filters)
	columns = get_columns(filters)
	return columns, data, [], chart


def get_data(filters):
	if not filters.get("date_range"):
		return []

	status_filter = (
		"Confirmed, Not confirmed" if filters.get("status") == "Confirmed and not confirmed" else "Confirmed"
	)

	resource_booking = frappe.get_all(
		"Resource Booking",
		filters={
			"starts_on": ("between", filters.get("date_range")),
			"status": ("in", (f"{status_filter}")),
		},
		fields=["status", "name", "booking_resource", "starts_on", "ends_on"],
	)

	resources_dict = defaultdict(dict)

	resource_list = list(set(ib.booking_resource for ib in resource_booking))
	holidays = get_holidays(filters.get("company"), filters.get("date_range"))
	for resource in resource_list:
		capacity_per_day, total_capacity = get_calendar_capacity(
			filters.get("date_range"), resource, holidays
		)
		resources_dict[resource]["capacity"] = total_capacity

	# Get hours booked per resource
	for ib in resource_booking:
		resource = ib["booking_resource"]

		if "total" not in resources_dict[resource]:
			resources_dict[resource]["total"] = 0.0

		if "bookings" not in resources_dict[resource]:
			resources_dict[resource]["bookings"] = []

		if "free_hours" not in resources_dict[resource]:
			resources_dict[resource]["free_hours"] = 0.0

		if "billed_hours" not in resources_dict[resource]:
			resources_dict[resource]["billed_hours"] = 0.0

		if "average_price" not in resources_dict[resource]:
			resources_dict[resource]["average_price"] = 0.0

		if filters.show_billing:
			ib["total_price"] = get_item_booking_price(ib.name)

		diff = timedelta(0)
		for date in get_dates_from_timegrain(ib.get("starts_on"), ib.get("ends_on")):
			booking_start = get_datetime(ib.get("starts_on"))
			booking_end = get_datetime(ib.get("ends_on"))
			if getdate(ib.get("starts_on")) != getdate(date):
				booking_start = get_datetime(date)
			if getdate(ib.get("ends_on")) != getdate(date):
				booking_end = get_datetime(date) + timedelta(days=1)

			diff += booking_end - booking_start

		ib["total"] = flt(diff.total_seconds() / 3600.0)

		if filters.show_billing:
			ib["average_price"] = ib["total_price"] / (ib["total"] or 1)
			ib["free_hours"] = ib["total"] if ib["total_price"] == 0 else 0.0
			ib["billed_hours"] = ib["total"] if ib["total_price"] > 0 else 0.0

		resources_dict[resource]["total"] += ib["total"]
		resources_dict[resource]["bookings"].append(ib)
		if filters.show_billing:
			resources_dict[resource]["free_hours"] += ib["free_hours"]
			resources_dict[resource]["billed_hours"] += ib["billed_hours"]

	if filters.show_billing:
		for resource in resources_dict:
			resources_dict[resource]["average_price"] = sum(
				x["total_price"] for x in resources_dict[resource]["bookings"]
			) / (resources_dict[resource]["total"] or 1)

	for resource in resources_dict:
		capacity = resources_dict[resource]["capacity"]
		resources_dict[resource]["percent"] = (resources_dict[resource]["total"] / capacity if capacity else 1.0) * 100.0

	sorted_list = sorted(
		[{"item": resource, "booking_resource": resource, **resources_dict[resource]} for resource in resources_dict],
		key=lambda x: x["item"].lower(),
	)

	if filters.show_bookings:
		output = []
		for row in sorted_list:
			output.append(row)
			for booking in row.get("bookings"):
				booking["item"] = None
				booking["resource_booking"] = booking.name
				booking["booking_dates"] = (
					f"{format_date(booking.starts_on)} - {format_date(booking.ends_on)}"
					if getdate(booking.starts_on) != getdate(booking.ends_on)
					else format_date(booking.starts_on)
				)
				output.append(booking)
	else:
		output = sorted_list

	chart_data = get_chart_data(output)

	return output, chart_data


def get_holidays(company, date_range):
	holiday_list = frappe.get_cached_value("Company", company, "default_holiday_list")
	holidays = frappe.get_all(
		"Holiday",
		filters={
			"parent": holiday_list,
			"holiday_date": ("between", date_range),
		},
		pluck="holiday_date",
	)

	return holidays


def get_calendar_capacity(date_range, resource, holidays=None):
	if not holidays:
		holidays = []

	calendars = get_resource_calendars(resource)

	for day in calendars:
		start_time = calendars[day].get("start_time") or timedelta()
		end_time = calendars[day].get("end_time") or timedelta(days=1)
		calendars[day]["capacity"] = (end_time - start_time).total_seconds() / 3600

	capacity_per_day = {}
	total_capacity = 0.0

	for date in get_dates_from_timegrain(date_range[0], date_range[1]):
		if date not in holidays:
			capacity_per_day[date] = calendars.get(date.strftime("%A"), {}).get("capacity") or 0.0
			total_capacity += capacity_per_day[date]
		else:
			capacity_per_day[date] = 0.0

	return capacity_per_day, total_capacity


def get_item_booking_price(resource_booking):
	sales_order_item, sales_order = frappe.qb.DocType("Sales Order Item"), frappe.qb.DocType("Sales Order")
	amounts = (
		frappe.qb.from_(sales_order_item)
		.from_(sales_order)
		.select(Sum(sales_order_item.amount))
		.where(
			(sales_order_item.resource_booking == resource_booking)
			& (sales_order.name == sales_order_item.parent)
			& (sales_order.docstatus == 1)
			& (sales_order.per_billed == 100.0)
		)
	).run()

	return flt(amounts[0][0])

def get_resource_calendars(resource: str):
	"""Return daily start/end times for a Booking Resource's calendar.

	Resolves the calendar via the ``get_resource_booking_calendar`` hook, which
	looks up the calendar linked in the resource's pricing table.
	"""
	daily_calendars = defaultdict(dict)
	for hook in frappe.get_hooks("get_resource_booking_calendar"):
		calendar = frappe.call(hook, resource=resource)
		if not calendar:
			continue
		if isinstance(calendar, str):
			calendar = frappe.get_doc("Resource Booking Calendar", calendar)
		if calendar:
			lines = calendar.get("booking_calendar")
			for day in ALL_DAYS:
				start_times = [l.start_time for l in lines if l.day == day]
				daily_calendars[day]["start_time"] = min(start_times) if start_times else None
				end_times = [l.end_time for l in lines if l.day == day]
				daily_calendars[day]["end_time"] = max(end_times) if end_times else None
			return daily_calendars

	return daily_calendars


def get_columns(filters):
	columns = [
		{"label": _("Booking Resource"), "fieldtype": "Data", "fieldname": "item", "width": 300},
	]

	if filters.show_bookings:
		columns.extend(
			[
				{
					"label": _("Resource Booking"),
					"fieldtype": "Link",
					"fieldname": "resource_booking",
					"options": "Resource Booking",
					"width": 200,
				},
				{
					"label": _("Dates"),
					"fieldtype": "Data",
					"fieldname": "booking_dates",
					"width": 200,
				},
			]
		)

	columns.extend(
		[
			{
				"label": _("Bookable Hours"),
				"fieldtype": "Float",
				"fieldname": "capacity",
				"width": 180,
			}
		]
	)

	if filters.show_billing:
		columns.extend(
			[
				{
					"label": _("Free Hours"),
					"fieldtype": "Float",
					"fieldname": "free_hours",
					"width": 180,
				},
				{
					"label": _("Billed Hours"),
					"fieldtype": "Float",
					"fieldname": "billed_hours",
					"width": 180,
				},
				{
					"label": _("Average Price / Hour"),
					"fieldtype": "Currency",
					"fieldname": "average_price",
					"width": 180,
				},
			]
		)

	columns.extend(
		[
			{
				"label": _("Hours Booked"),
				"fieldtype": "Float",
				"fieldname": "total",
				"width": 180,
			},
			{
				"label": _("Booking rate"),
				"fieldtype": "Percent",
				"fieldname": "percent",
				"width": 180,
				"bold": 1,
			},
		]
	)

	return columns


def get_chart_data(data):
	chart_data = [x for x in data if x.get("bookings")]
	return {
		"data": {
			"labels": [x.get("booking_resource") for x in chart_data],
			"datasets": [
				{
					"name": _("Capacity (Hours)"),
					"values": [round(x.get("capacity") or 0.0, 2) for x in chart_data],
				},
				{
					"name": _("Bookings (Hours)"),
					"values": [round(x.get("total") or 0.0, 2) for x in chart_data],
				},
			],
		},
		"type": "bar",
		"colors": ["#bae6cf", "green"],
	}
