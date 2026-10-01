# Copyright (c) 2025, Dokos SAS and Contributors
# See license.txt

from collections import defaultdict
from datetime import date, datetime

import frappe
from frappe.query_builder.functions import Coalesce, Count, Date, Sum
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
UNSIGNED_CONTRACT_STATUSES = ("Pending", "Pending Signature")


@frappe.whitelist()
def get_booking_heatmap_data(start, end):
	"""Return {date_str: booking_count} for confirmed bookings in the range."""
	rb = frappe.qb.DocType("Resource Booking")
	data = (
		frappe.qb.from_(rb)
		.select(Date(rb.starts_on).as_("day"), Count("*").as_("cnt"))
		.where(
			(rb.status.isin(["Confirmed", "Not confirmed"])) & (rb.starts_on >= start) & (rb.starts_on <= end)
		)
		.groupby(Date(rb.starts_on))
		.run(as_dict=True)
	)

	return {str(row.day): row.cnt for row in data}


def _get_daily_available_hours(resource_name, weekday):
	"""Return total available hours for a resource on a given weekday.

	Finds all Booking Availability records linked via Booking Resource Pricing,
	collects their time slots for the weekday, merges overlapping intervals,
	and returns the sum of merged durations in hours.
	"""
	day_name = DAY_NAMES[weekday]

	brp = frappe.qb.DocType("Booking Resource Pricing")
	bas = frappe.qb.DocType("Booking Availability Slot")
	slots = (
		frappe.qb.from_(brp)
		.join(bas)
		.on(bas.parent == brp.availability)
		.select(bas.day, bas.start_time, bas.end_time)
		.distinct()
		.where((brp.parent == resource_name) & (brp.parenttype == "Booking Resource") & (bas.day == day_name))
		.run(as_dict=True)
	)

	if not slots:
		return 0.0

	# Convert timedelta start_time/end_time to (start_seconds, end_seconds)
	intervals = []
	for slot in slots:
		start_sec = slot.start_time.total_seconds()
		end_sec = slot.end_time.total_seconds()
		if end_sec > start_sec:
			intervals.append((start_sec, end_sec))

	if not intervals:
		return 0.0

	# Merge overlapping intervals
	intervals.sort()
	merged = [intervals[0]]
	for start_sec, end_sec in intervals[1:]:
		prev_start, prev_end = merged[-1]
		if start_sec <= prev_end:
			merged[-1] = (prev_start, max(prev_end, end_sec))
		else:
			merged.append((start_sec, end_sec))

	return sum((end - start) / 3600.0 for start, end in merged)


def _get_booked_hours(resource_name, day_start, day_end):
	"""Return total booked hours for a resource on a given day.

	Each booking is clipped to the day boundaries before summing.
	"""
	rb = frappe.qb.DocType("Resource Booking")
	bookings = (
		frappe.qb.from_(rb)
		.select(rb.starts_on, rb.ends_on)
		.where(
			(rb.booking_resource == resource_name)
			& (rb.status.isin(["Confirmed", "Not confirmed"]))
			& (rb.starts_on <= day_end)
			& (rb.ends_on >= day_start)
		)
		.run(as_dict=True)
	)

	total_hours = 0.0
	for booking in bookings:
		effective_start = max(booking.starts_on, day_start)
		effective_end = min(booking.ends_on, day_end)
		delta = (effective_end - effective_start).total_seconds()
		if delta > 0:
			total_hours += delta / 3600.0

	return total_hours


@frappe.whitelist()
def get_occupancy_data():
	"""Return per-resource occupancy for today (in hours)."""
	now = now_datetime()
	today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
	today_end = now.replace(hour=23, minute=59, second=59, microsecond=0)

	resources = frappe.get_all(
		"Booking Resource",
		filters={"disabled": 0},
		fields=["name", "label", "simultaneous_bookings_allowed"],
	)

	result = []
	for resource in resources:
		simultaneous = cint(resource.simultaneous_bookings_allowed) or 1
		available_hours = _get_daily_available_hours(resource.name, now.weekday())
		booked_hours = _get_booked_hours(resource.name, today_start, today_end)

		result.append(
			{
				"label": resource.label,
				"booked": flt(booked_hours, 2),
				"capacity": flt(available_hours * simultaneous, 2),
			}
		)

	return result


@frappe.whitelist()
def get_credit_burndown_data(days=30):
	"""Return per-credit-type consumption sparkline data."""
	days = cint(days) or 30
	end_date = getdate(today())
	start_date = add_days(end_date, -days)

	credit_types = frappe.get_all(
		"Booking Credit Type",
		filters={"disabled": 0},
		fields=["name", "label"],
	)

	result = []
	for ct in credit_types:
		bcl = frappe.qb.DocType("Booking Credit Ledger")
		ledger_entries = (
			frappe.qb.from_(bcl)
			.select(Date(bcl.date).as_("day"), Sum(bcl.credits).as_("net"))
			.where((bcl.booking_credit_type == ct.name) & (bcl.date >= start_date) & (bcl.date <= end_date))
			.groupby(Date(bcl.date))
			.orderby(Date(bcl.date))
			.run(as_dict=True)
		)

		bc = frappe.qb.DocType("Booking Credit")
		res_total = (
			frappe.qb.from_(bc)
			.select(Coalesce(Sum(bc.balance), 0))
			.where(
				(bc.booking_credit_type == ct.name)
				& (bc.docstatus == 1)
				& ((bc.expiration_date.isnull()) | (bc.expiration_date >= today()))
			)
			.run()
		)
		total_available = cint(res_total[0][0]) if res_total else 0

		res_before = (
			frappe.qb.from_(bcl)
			.select(Coalesce(Sum(bcl.credits), 0))
			.where((bcl.booking_credit_type == ct.name) & (bcl.date < start_date))
			.run()
		)
		credits_before = cint(res_before[0][0]) if res_before else 0

		daily_map = {str(e.day): cint(e.net) for e in ledger_entries}
		series = []
		running = credits_before
		cursor = start_date

		while cursor <= end_date:
			day_str = str(cursor)
			running += daily_map.get(day_str, 0)
			series.append({"date": day_str, "balance": max(0, running)})
			cursor = add_days(cursor, 1)

		projected_depletion_days = None
		if len(series) >= 2:
			first_balance = series[0]["balance"]
			last_balance = series[-1]["balance"]
			consumed = first_balance - last_balance
			if consumed > 0 and last_balance > 0:
				daily_rate = consumed / days
				projected_depletion_days = round(last_balance / daily_rate)
			elif consumed > 0 and last_balance <= 0:
				projected_depletion_days = 0

		result.append(
			{
				"label": ct.label,
				"series": series,
				"total_available": total_available,
				"projected_depletion_days": projected_depletion_days,
			}
		)

	return result


@frappe.whitelist()
def get_availability_matrix_data(start):
	"""Return 7-day availability matrix for all resources (in hours)."""
	start_date = getdate(start)
	days = [str(add_days(start_date, i)) for i in range(7)]

	resources = frappe.get_all(
		"Booking Resource",
		filters={"disabled": 0},
		fields=["name", "label", "simultaneous_bookings_allowed"],
		order_by="label asc",
	)

	matrix = {}
	resource_labels = []

	for resource in resources:
		resource_labels.append(resource.label)
		matrix[resource.label] = {}

		simultaneous = cint(resource.simultaneous_bookings_allowed) or 1

		for day_str in days:
			day_date = getdate(day_str)
			day_start = datetime(day_date.year, day_date.month, day_date.day, 0, 0, 0)
			day_end = datetime(day_date.year, day_date.month, day_date.day, 23, 59, 59)

			available_hours = _get_daily_available_hours(resource.name, day_date.weekday())
			booked_hours = _get_booked_hours(resource.name, day_start, day_end)

			matrix[resource.label][day_str] = {
				"booked": flt(booked_hours, 2),
				"capacity": flt(available_hours * simultaneous, 2),
			}

	return {
		"resources": resource_labels,
		"days": days,
		"matrix": matrix,
	}


@frappe.whitelist()
def get_contract_occupancy_data(start, end):
	"""Return contractable resources and the contracts holding them between start and end."""
	start_date, end_date = getdate(start), getdate(end)
	holdings = [
		holding
		for holding in _get_contract_holdings(start_date, end_date)
		if max(holding.start, start_date) <= min(holding.end or end_date, end_date)
	]
	# The widgets stack the contracts of a shared resource in this order.
	holdings.sort(key=lambda holding: (holding.start, holding.end or date.max, holding.name))
	resources = _get_contractable_resources({holding.resource for holding in holdings})
	capacities = {resource["name"]: resource["capacity"] for resource in resources}
	return {
		"resources": resources,
		"contracts": holdings,
		"periods": _get_occupancy_periods(holdings, capacities, start_date, end_date),
	}


def _get_occupancy_periods(holdings, capacities, start_date, end_date):
	"""Split each held resource's window into periods of constant occupancy.

	One signed contract is assumed to take one of the resource's simultaneous bookings.
	"""
	holdings_by_resource = defaultdict(list)
	for holding in holdings:
		holdings_by_resource[holding.resource].append(holding)

	periods = []
	for resource, resource_holdings in holdings_by_resource.items():
		capacity = capacities.get(resource, 1)
		boundaries = sorted(
			{start_date, add_days(end_date, 1)}
			| {max(holding.start, start_date) for holding in resource_holdings}
			| {add_days(holding.end, 1) for holding in resource_holdings if holding.end and holding.end < end_date}
		)
		for start, next_start in zip(boundaries, boundaries[1:]):
			present = [
				holding
				for holding in resource_holdings
				if holding.start <= start and (not holding.end or holding.end >= start)
			]
			if not present:
				continue
			signed = sum(holding.state == "occupied" for holding in present)
			taken = min(signed, capacity)
			state = _get_occupancy_state(signed, capacity)
			previous = periods[-1] if periods else None
			if (
				previous
				and (previous.resource, previous.taken, previous.state) == (resource, taken, state)
				and add_days(previous.end, 1) == start
			):
				previous.end = add_days(next_start, -1)
				continue
			periods.append(
				frappe._dict(
					resource=resource, start=start, end=add_days(next_start, -1), taken=taken, state=state
				)
			)
	return periods


def _get_occupancy_state(signed, capacity):
	"""Pending contracts only colour a resource that no signed contract holds."""
	if signed >= capacity:
		return "full"
	if signed:
		return "partial"
	return "pending"


def _get_contract_holdings(start_date, end_date):
	"""Return one row per contract and resource, with the period the contract really holds it."""
	rows = frappe.get_list(
		"Booking Contract",
		filters={"docstatus": 1, "contract_start_date": ("<=", end_date)},
		or_filters=[["contract_end_date", "is", "not set"], ["contract_end_date", ">=", start_date]],
		fields=[
			"name",
			"status",
			"amended_contract",
			"amendment_start_date",
			"signature_datetime",
			"contract_start_date as start",
			"contract_end_date as end",
			"customer",
			"customer.customer_name",
			"resources.booking_resource as resource",
		],
		order_by="contract_start_date asc",
	)
	periods = _get_effective_periods({row.name: row for row in rows}.values())

	holdings = []
	# The resources table does not prevent listing the same resource twice.
	for row in {(row.name, row.resource): row for row in rows}.values():
		row.start, row.end = periods[row.name]
		is_pending = row.status in UNSIGNED_CONTRACT_STATUSES
		# Signing an amendment sets every other amendment of the contract to Terminated,
		# including unsigned ones that never took effect.
		is_dropped_amendment = row.amended_contract and not row.signature_datetime and not is_pending
		# Terminations always set an end date, but scripts that db_set the status do not:
		# trust the status rather than show the contract as never ending.
		is_undated_termination = not row.amended_contract and row.status == "Terminated" and not row.end
		if (
			not row.resource
			or is_dropped_amendment
			or is_undated_termination
			or (row.end and row.end < row.start)
		):
			continue
		# Users without read access on Customer get no customer_name through the link.
		row.customer = row.customer_name or row.customer
		row.state = "pending" if is_pending else "occupied"
		holdings.append(row)
	return _merge_continued_holdings(holdings)


def _get_effective_periods(contracts):
	"""Return {contract: (start, end)} once signed amendments have taken over.

	An amendment copies its original's dates but only applies from its amendment start date,
	and only once signed: it then ends the original and any amendment signed before it.
	"""
	periods = {}
	signed_chains = defaultdict(list)
	for contract in contracts:
		start = contract.start
		if contract.amended_contract:
			start = max(start, getdate(contract.amendment_start_date))
		periods[contract.name] = (start, contract.end)
		if not contract.amended_contract or contract.signature_datetime:
			signed_chains[contract.amended_contract or contract.name].append(contract)

	for chain in signed_chains.values():
		chain.sort(key=lambda contract: contract.signature_datetime or datetime.min)
		takeover = None
		for contract in reversed(chain):
			start, end = periods[contract.name]
			if takeover:
				periods[contract.name] = (start, min(end or takeover, add_days(takeover, -1)))
			if contract.amended_contract:
				takeover = min(takeover or start, start)
	return periods


def _merge_continued_holdings(holdings):
	"""Join back-to-back periods of one contract and its amendments on the same resource."""
	latest = {}
	merged = []
	for holding in sorted(holdings, key=lambda holding: holding.start):
		key = (holding.amended_contract or holding.name, holding.resource, holding.state)
		previous = latest.get(key)
		if previous and previous.end and add_days(previous.end, 1) == holding.start:
			previous.update(name=holding.name, end=holding.end)
			continue
		latest[key] = holding
		merged.append(holding)
	return merged


def _get_contractable_resources(contracted_resources):
	offered_resources = frappe.get_all(
		"Booking Contract Type",
		filters={"disabled": 0},
		fields=["resources.booking_resource as resource"],
	)
	candidates = contracted_resources | {row.resource for row in offered_resources if row.resource}
	if not candidates:
		return []

	resources = frappe.get_list(
		"Booking Resource",
		filters={"name": ("in", list(candidates))},
		fields=["name", "label", "venue", "disabled", "simultaneous_bookings_allowed"],
		order_by="venue asc, label asc",
	)
	return [
		{
			"name": resource.name,
			"label": resource.label,
			"venue": resource.venue,
			"capacity": cint(resource.simultaneous_bookings_allowed) or 1,
		}
		for resource in resources
		if not resource.disabled or resource.name in contracted_resources
	]
