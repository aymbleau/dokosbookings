// Copyright (c) 2026, Dokos SAS and Contributors
// See license.txt

frappe.provide("bookings.ui");

const TIMELINE_LABEL_WIDTH = 180;
const TIMELINE_VISIBLE_DAYS = 92;
const TIMELINE_MIN_DAY_WIDTH = 6;
const TIMELINE_MIN_LABELLED_BAR_WIDTH = 56;
const TIMELINE_MIN_LABELLED_MONTH_DAYS = 10;
// Custom HTML Blocks render in a shadow root, out of reach of the desk icon sprite.
const CHEVRON = `<i class="contract-occupancy-chevron"></i>`;

class ContractOccupancyWidget {
	constructor(opts) {
		Object.assign(this, opts);
		this.today = frappe.datetime.get_today();
		this.wrapper.addEventListener("click", (event) => this.follow_link(event));
		this.show();
	}

	show() {
		this.wrapper.innerHTML = `<div class="contract-occupancy-loading">${__("Loading")}...</div>`;
		frappe
			.xcall("bookings.bookings.api.widgets.get_contract_occupancy_data", {
				start: this.today,
				end: this.get_end_date(),
			})
			.then(({ resources, contracts }) => {
				this.resources = resources;
				this.contracts_by_resource = group_by(contracts, (contract) => contract.resource);
				this.render();
			})
			.catch((error) => {
				console.error(error);
				this.wrapper.innerHTML = `<div class="contract-occupancy-empty">${__(
					"Could not load contract occupancy"
				)}</div>`;
			});
	}

	render_frame(title, body, legend_states = []) {
		this.wrapper.innerHTML = `
			<div class="contract-occupancy">
				<div class="contract-occupancy-header">
					<span class="contract-occupancy-title">${title}</span>
					${render_legend(legend_states)}
				</div>
				${
					this.resources.length
						? body
						: `<div class="contract-occupancy-empty">${__("No resource is offered in a booking contract type")}</div>`
				}
			</div>
		`;
	}

	render_by_venue(render_resources) {
		const venues = group_by(this.resources, (resource) => resource.venue || "");
		return [...venues]
			.map(
				([venue, resources]) => `
					${
						venues.size > 1
							? `<div class="contract-occupancy-venue"><span>${frappe.utils.escape_html(
									venue || __("No venue")
							  )}</span></div>`
							: ""
					}
					${render_resources(resources)}
				`
			)
			.join("");
	}

	get_contracts(resource, day) {
		return (this.contracts_by_resource.get(resource.name) || []).filter(
			(contract) => contract.start <= day && (!contract.end || contract.end >= day)
		);
	}

	follow_link(event) {
		const link = event.target.closest("a[href]");
		if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) return;

		event.preventDefault();
		link.closest("[popover]")?.hidePopover();
		const url = new URL(link.href);
		frappe.router.push_state(url.pathname, url.search);
	}
}

bookings.ui.ContractOccupancySnapshot = class ContractOccupancySnapshot extends ContractOccupancyWidget {
	get_end_date() {
		return this.today;
	}

	render() {
		const states = this.resources.map((resource) =>
			get_state(this.get_contracts(resource, this.today))
		);
		this.render_frame(
			__("Contract Occupancy"),
			`
				${this.render_summary(states)}
				${this.render_by_venue(
					(resources) =>
						`<div class="contract-occupancy-tiles">${resources
							.map((resource) => this.render_tile(resource))
							.join("")}</div>`
				)}
			`
		);
	}

	render_summary(states) {
		const counts = { occupied: 0, pending: 0, vacant: 0 };
		states.forEach((state) => counts[state]++);
		const { taken, capacity } = this.count_places();
		const rate = Math.round((taken / capacity) * 100);
		const explanation = frappe.utils.escape_html(
			__(
				'Each resource offers as many places as its "Simultaneous bookings allowed". Each signed contract in force today takes one place, up to that limit. Contracts pending signature take none.'
			)
		);

		return `
			<div class="contract-occupancy-summary">
				<div class="contract-occupancy-rate">
					<span class="contract-occupancy-rate-value">${rate}%</span>
					<span class="contract-occupancy-rate-caption">${__("{0} of {1} places occupied", [
						taken,
						capacity,
					])}</span>
					<span class="contract-occupancy-info" tabindex="0" role="img"
						title="${explanation}" aria-label="${explanation}">i</span>
				</div>
				<div class="contract-occupancy-bar">
					${Object.entries(counts)
						.map(
							([state, count]) =>
								`<span class="is-${state}" style="flex-grow: ${count}"></span>`
						)
						.join("")}
				</div>
				<div class="contract-occupancy-counts">
					${Object.entries(counts)
						.map(
							([state, count]) => `
								<span class="contract-occupancy-legend-item">
									<span class="contract-occupancy-swatch is-${state}"></span>
									${get_state_label(state)}
									<strong>${count}</strong>
								</span>
							`
						)
						.join("")}
				</div>
			</div>
		`;
	}

	count_places() {
		let taken = 0;
		let capacity = 0;
		for (const resource of this.resources) {
			const signed = this.get_contracts(resource, this.today).filter(
				(contract) => contract.state === "occupied"
			);
			// One contract is assumed to hold one booking of the resource.
			taken += Math.min(signed.length, resource.capacity);
			capacity += resource.capacity;
		}
		return { taken, capacity };
	}

	render_tile(resource) {
		const contracts = this.get_contracts(resource, this.today);
		const state = get_state(contracts);
		const label = frappe.utils.escape_html(resource.label);

		if (state === "vacant") {
			return `
				<a class="contract-occupancy-tile is-vacant" href="${frappe.utils.get_form_link(
					"Booking Resource",
					resource.name
				)}">
					<span class="contract-occupancy-tile-label">${label}</span>
					<span class="contract-occupancy-tile-detail">${__("Vacant")}</span>
				</a>
			`;
		}

		const until = describe_furthest_end(contracts);
		if (contracts.length > 1) {
			return this.render_shared_tile(this.resources.indexOf(resource), contracts, label, until);
		}

		const [contract] = contracts;
		return `
			<a class="contract-occupancy-tile is-${state}"
				href="${frappe.utils.get_form_link("Booking Contract", contract.name)}"
				title="${frappe.utils.escape_html(describe_contracts(contracts))}">
				<span class="contract-occupancy-tile-label">${label}</span>
				<span class="contract-occupancy-tile-customer">${frappe.utils.escape_html(
					contract.customer
				)}</span>
				<span class="contract-occupancy-tile-detail">${until}</span>
			</a>
		`;
	}

	render_shared_tile(index, contracts, label, until) {
		const popover = `contract-occupancy-popover-${index}`;

		return `
			<button type="button" class="contract-occupancy-tile is-${get_state(contracts)}"
				popovertarget="${popover}" style="anchor-name: --${popover}">
				<span class="contract-occupancy-tile-label">${label}</span>
				<span class="contract-occupancy-tile-customer">${describe_count(contracts)}${CHEVRON}</span>
				<span class="contract-occupancy-tile-detail">${until}</span>
			</button>
			<div popover id="${popover}" class="contract-occupancy-popover"
				style="position-anchor: --${popover}">
				${contracts
					.map(
						(contract) => `
							<a class="contract-occupancy-popover-item"
								href="${frappe.utils.get_form_link("Booking Contract", contract.name)}">
								<span class="contract-occupancy-swatch is-${contract.state}"></span>
								<span class="contract-occupancy-popover-customer">${frappe.utils.escape_html(
									contract.customer
								)}</span>
								<span class="contract-occupancy-popover-period">${describe_period(
									contract
								)} · ${get_state_label(contract.state)}</span>
							</a>
						`
					)
					.join("")}
			</div>
		`;
	}
};

bookings.ui.ContractOccupancyTimeline = class ContractOccupancyTimeline extends ContractOccupancyWidget {
	constructor(opts) {
		super(opts);
		this.wrapper.addEventListener("click", (event) => this.toggle_row(event));
	}

	get_end_date() {
		return moment(this.today).add(12, "months").subtract(1, "days").format("YYYY-MM-DD");
	}

	render() {
		this.days = get_days_between(this.today, this.get_end_date());
		this.render_frame(
			__("Contract Occupancy Timeline"),
			`
				<div class="contract-timeline-scroll">
					<div class="contract-timeline">
						${this.render_months()}
						${this.render_by_venue((resources) =>
							resources.map((resource) => this.render_row(resource)).join("")
						)}
					</div>
				</div>
			`,
			["occupied", "pending"]
		);
		this.fit_quarter_in_view();
	}

	// ponytail: day width is measured once at render; add a ResizeObserver if resized layouts matter.
	fit_quarter_in_view() {
		const scroll = this.wrapper.querySelector(".contract-timeline-scroll");
		const timeline = this.wrapper.querySelector(".contract-timeline");
		if (!scroll) return;

		const day_width = Math.max(
			TIMELINE_MIN_DAY_WIDTH,
			(scroll.clientWidth - TIMELINE_LABEL_WIDTH) / TIMELINE_VISIBLE_DAYS
		);
		timeline.style.setProperty("--day", `${day_width}px`);
		timeline.style.setProperty("--label-width", `${TIMELINE_LABEL_WIDTH}px`);
		timeline.style.setProperty("--week-offset", `${get_days_until_monday(this.today)}`);
		timeline.style.width = `${TIMELINE_LABEL_WIDTH + this.days.length * day_width}px`;

		for (const bar of timeline.querySelectorAll(".contract-timeline-bar")) {
			bar.classList.toggle(
				"is-labelled",
				bar.dataset.days * day_width >= TIMELINE_MIN_LABELLED_BAR_WIDTH
			);
		}
	}

	render_months() {
		const month_starts = this.get_month_starts();
		const labelled_months =
			month_starts[1] < TIMELINE_MIN_LABELLED_MONTH_DAYS ? month_starts.slice(1) : month_starts;

		return `
			<div class="contract-timeline-row contract-timeline-months">
				<div class="contract-timeline-label"></div>
				<div class="contract-timeline-track">
					${labelled_months
						.map((offset) => {
							const length =
								(month_starts.find((start) => start > offset) ?? this.days.length) - offset;
							return `
								<span class="contract-timeline-month"
									style="left: calc(var(--day) * ${offset}); width: calc(var(--day) * ${length})">
									<span>${moment(this.days[offset]).format("MMM YYYY")}</span>
								</span>
							`;
						})
						.join("")}
				</div>
			</div>
		`;
	}

	render_row(resource) {
		const month_lines = this.get_month_starts()
			.slice(1)
			.map(
				(offset) =>
					`<span class="contract-timeline-month-line" style="left: calc(var(--day) * ${offset})"></span>`
			)
			.join("");

		const groups = group_overlapping(this.get_spans(resource));
		const lane_count = Math.max(0, ...groups.map((group) => group.spans.length));
		const toggle =
			lane_count > 1
				? `<button type="button" class="contract-timeline-toggle" data-toggle-row
						aria-expanded="false" aria-label="${__("Show each contract")}">${CHEVRON}</button>`
				: "";

		return `
			<div class="contract-timeline-row" style="--lanes: ${lane_count}">
				<div class="contract-timeline-label">
					<a class="contract-timeline-name" href="${frappe.utils.get_form_link(
						"Booking Resource",
						resource.name
					)}" title="${frappe.utils.escape_html(resource.label)}">${frappe.utils.escape_html(
			resource.label
		)}</a>
					${toggle}
				</div>
				<div class="contract-timeline-track">
					${month_lines}
					${groups.map((group) => this.render_group(group)).join("")}
				</div>
			</div>
		`;
	}

	render_group({ offset, end, spans }) {
		if (spans.length === 1) return this.render_contract_bar(spans[0]);

		const contracts = spans.map((span) => span.contract);
		return `
			<button type="button" data-toggle-row aria-expanded="false"
				${this.get_bar_attributes({ offset, end }, contracts, "is-group")}>
				<span>${describe_count(contracts)}${CHEVRON}</span>
			</button>
			${spans
				.map((span, lane) => this.render_contract_bar({ ...span, lane }, "is-lane"))
				.join("")}
		`;
	}

	render_contract_bar(span, classes = "") {
		return `
			<a href="${frappe.utils.get_form_link("Booking Contract", span.contract.name)}"
				${this.get_bar_attributes(span, [span.contract], classes)}>
				<span>${frappe.utils.escape_html(span.contract.customer)}</span>
			</a>
		`;
	}

	get_bar_attributes({ offset, end, lane = 0 }, contracts, classes = "") {
		const length = end - offset + 1;
		const continues_after =
			end === this.days.length - 1 &&
			contracts.some((contract) => !contract.end || contract.end > this.days[end]);

		return `
			class="contract-timeline-bar is-${get_state(contracts)} ${
			continues_after ? "continues-after" : ""
		} ${classes}"
			data-days="${length}"
			style="left: calc(var(--day) * ${offset}); width: calc(var(--day) * ${length}); --lane: ${lane}"
			title="${frappe.utils.escape_html(describe_contracts(contracts))}"
		`;
	}

	// Overlap groups rely on contracts arriving sorted by start date.
	get_spans(resource) {
		const last_offset = this.days.length - 1;
		return (this.contracts_by_resource.get(resource.name) || []).map((contract) => ({
			contract,
			offset: Math.max(0, moment(contract.start).diff(this.today, "days")),
			end: contract.end
				? Math.min(last_offset, moment(contract.end).diff(this.today, "days"))
				: last_offset,
		}));
	}

	toggle_row(event) {
		const toggle = event.target.closest("[data-toggle-row]");
		if (!toggle) return;

		const row = toggle.closest(".contract-timeline-row");
		const label_toggle = row.querySelector(".contract-timeline-toggle");
		label_toggle.setAttribute("aria-expanded", row.classList.toggle("is-unfolded"));
		// The folded bar disappears once its row unfolds: keep keyboard focus in the row.
		label_toggle.focus();
	}

	get_month_starts() {
		return this.days.flatMap((day, offset) => (offset === 0 || day.endsWith("-01") ? [offset] : []));
	}
};

function get_state(contracts) {
	if (contracts.some((contract) => contract.state === "occupied")) return "occupied";
	if (contracts.length) return "pending";
	return "vacant";
}

function get_state_label(state) {
	return {
		occupied: __("Occupied"),
		pending: __("Pending Signature"),
		vacant: __("Vacant"),
	}[state];
}

function render_legend(states) {
	return `<div class="contract-occupancy-legend">${states
		.map(
			(state) =>
				`<span class="contract-occupancy-legend-item"><span class="contract-occupancy-swatch is-${state}"></span>${get_state_label(
					state
				)}</span>`
		)
		.join("")}</div>`;
}

function describe_count(contracts) {
	const pending = contracts.filter((contract) => contract.state === "pending").length;
	const signed = contracts.length - pending;
	const counts = [];
	if (signed) counts.push(signed === 1 ? __("1 contract") : __("{0} contracts", [signed]));
	if (pending) counts.push(__("{0} pending", [pending]));
	return counts.join(" + ");
}

function describe_furthest_end(contracts) {
	if (contracts.some((contract) => !contract.end)) return __("Open-ended");

	const furthest_end = contracts
		.map((contract) => contract.end)
		.sort()
		.at(-1);
	return __("Until {0}", [frappe.datetime.str_to_user(furthest_end)]);
}

function describe_period(contract) {
	return contract.end
		? __("{0} to {1}", [
				frappe.datetime.str_to_user(contract.start),
				frappe.datetime.str_to_user(contract.end),
		  ])
		: __("From {0}, open-ended", [frappe.datetime.str_to_user(contract.start)]);
}

function describe_contracts(contracts) {
	return contracts
		.map(
			(contract) =>
				`${contract.customer} · ${describe_period(contract)} · ${get_state_label(
					contract.state
				)}`
		)
		.join("\n");
}

function group_overlapping(spans) {
	const groups = [];
	for (const span of spans) {
		const group = groups.at(-1);
		if (group && span.offset <= group.end) {
			group.spans.push(span);
			group.end = Math.max(group.end, span.end);
		} else {
			groups.push({ offset: span.offset, end: span.end, spans: [span] });
		}
	}
	return groups;
}

function get_days_between(start, end) {
	const days = [];
	for (const day = moment(start); day.isSameOrBefore(end, "day"); day.add(1, "days")) {
		days.push(day.format("YYYY-MM-DD"));
	}
	return days;
}

function group_by(items, get_key) {
	const groups = new Map();
	for (const item of items) {
		const key = get_key(item);
		if (!groups.has(key)) groups.set(key, []);
		groups.get(key).push(item);
	}
	return groups;
}

function get_days_until_monday(day) {
	return (8 - moment(day).isoWeekday()) % 7;
}
