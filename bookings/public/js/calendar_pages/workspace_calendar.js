// Copyright (c) 2025, Dokos SAS and Contributors
// See license.txt

import "frappe/public/js/frappe/ui/web_calendar";

frappe.provide("bookings.ui")

bookings.ui.WorkspaceCalendar = class WorkspaceCalendar {
	constructor(opts) {
		Object.assign(this, opts);
		this.calendar = {};
		this.show();
	}

	show() {
		this.build_calendar();
	}

	build_calendar() {
		this.calendar = new Calendar({
			wrapper: this.wrapper,
			parent: this,
		});
	}
};

const RESOURCE_KEY = "booking_resource";

class Calendar extends frappe.ui.BaseWebCalendar {
	init(opts) {
		this.parent = opts.parent;
		this.field_map = {
			start: "starts_on",
			end: "ends_on",
			id: "name",
			title: "title",
			allDay: "all_day",
			rrule: "rrule",
			color: "color",
			status: "status",
			doctype: "doctype",
			notes: "notes",
			resourceId: RESOURCE_KEY,
		}
	}

	render() {
		super.render();
		this.bind_localstorage();
	}

	getEvents(parameters) {
		return frappe
			.call("bookings.bookings.doctype.resource_booking.resource_booking.get_events_for_calendar", {
				doctype: "Resource Booking",
				field_map: this.field_map,
				start: this.format_ymd(parameters.start),
				end: this.format_ymd(parameters.end),
				fields: ["booking_resource"]
			})
			.then((result) => {
				const events = this.map_events(result.message || []);
				return events;
			});
	}

	map_events(events) {
		return events.map(event => {
			Object.entries(this.field_map).forEach(([key, value]) => {
				event[key] = event[value]
			});

			// The timeline row already names the resource: label the event with who booked it
			event.full_title = event.title;
			event.title = event.party_title || event.user_full_name || event.title;

			// @dokos: v5 keeps the event color and its own tentative style; the switch to the desk
			// calendar's prepare_colors (bookings!903) is develop-only
			if (event.status === "Not confirmed") {
				event.classNames = ["fc-event--outlined", "fc-event--tentative"];
				event.borderColor = event.color;
				event.backgroundColor = "var(--card-bg)";
				event.textColor = "var(--text-color)";
			}

			return event;
		})
	}

	getSelectAllow(selectInfo) {
		return moment().diff(selectInfo.start) <= 0;
	}

	getValidRange() {
		return { start: moment().format("YYYY-MM-DD") };
	}

	get_plugins() {
		return frappe.FullCalendar.ResourcesPlugins
	}

	get_initial_display_view() {
		return localStorage.getItem("workspacecal_initialView") ?? "resourceTimelineMonth";
	}

	onEventClick(info) {
		const doctype = info.event.doctype || info.event.extendedProps.doctype || "Resource Booking";
		if (frappe.model.can_read(doctype)) {
			frappe.set_route("Form", doctype, info.event.id);
		}
	}

	calendar_options() {
		const options = super.calendar_options();
		Object.assign(options, {
			eventClassNames: "workspace-calendar",
			eventDidMount: (info) => this.add_hover_card(info),
			eventWillUnmount: (info) => $(info.el).data("es-hover-card")?.destroy(),
			eventMinWidth: 0,
			schedulerLicenseKey: frappe.boot.fullcalendar_scheduler_licence_key,
			resourceAreaColumns: this.get_resource_area_columns(),
			expandRows: true,
			headerToolbar: {
				left: "resourceTimelineWeek,resourceTimelineMonth",
				center: "prev,title,next",
				right: "today",
			},
			resources: function (parameters, callback) {
				return frappe
					.xcall("frappe.desk.calendar.get_resource_ids", {
						doctype: "Resource Booking",
						resource: RESOURCE_KEY,
					})
					.then((r) => {
						if (!r.length) {
							r.push({ id: null, title: __("None") });
						}
						callback(r);
					});
			},
		})

		delete options.noEventsContent;

		return options
	}

	add_hover_card(info) {
		frappe.ui.hover_card(info.el, {
			content: () => this.build_hover_card(info.event),
			side: "right",
			align: "start",
			open_delay: 300,
		});
	}

	build_hover_card(event) {
		const props = event.extendedProps;
		const card = document.createElement("div");
		card.className = "calendar-hover-card";

		const title = document.createElement("div");
		title.className = "calendar-hover-card__title";
		title.textContent = props.full_title || event.title;
		card.append(title);

		const list = document.createElement("dl");
		list.className = "calendar-hover-card__fields";
		for (const [label, value] of this.get_hover_card_rows(event)) {
			const row = document.createElement("div");
			const term = document.createElement("dt");
			term.textContent = label;
			const content = document.createElement("dd");
			content.textContent = value;
			row.append(term, content);
			list.append(row);
		}
		card.append(list);
		return card;
	}

	get_hover_card_rows(event) {
		const props = event.extendedProps;
		const party_label = props.party_type
			? __(props.party_type)
			: __("Party");
		const rows = [
			[__("Status"), props.status && __(props.status)],
			[__("Date"), this.format_event_range(event)],
			[
				__("Booking Resource"),
				props.booking_resource || props.resource_name,
			],
			[__("Item"), props.item_name],
			[__("Quantity"), props.qty > 1 ? String(props.qty) : null],
			[party_label, props.party_title],
			[__("User"), props.user_full_name],
			[__("Notes"), this.truncate(props.notes)],
		];
		return rows.filter(([, value]) => value);
	}

	format_event_range(event) {
		const options = event.allDay
			? { dateStyle: "medium" }
			: { dateStyle: "medium", timeStyle: "short" };
		// FullCalendar ends an all-day event at midnight on the next day
		const end =
			event.allDay && event.end
				? new Date(event.end.getTime() - 1)
				: event.end;
		const formatter = new Intl.DateTimeFormat(frappe.boot.lang, options);
		return formatter.formatRange(event.start, end || event.start);
	}

	truncate(text, length = 200) {
		const plain = strip_html(text || "").trim();
		return plain.length > length ? `${plain.slice(0, length)}…` : plain;
	}

	get_resource_area_columns() {
		return [
			{
				headerContent: __("Resources"),
				field: "title",
				width: "100%",
				cellContent: (arg) => {
					return arg.resource.title
				},
			},
		];
	}

	bind_localstorage() {
		const me = this;
		const btn_group = this.wrapper.querySelector('.fc-button-group');
		btn_group.addEventListener("click", function (e) {
			let value = e.target.className?.match(/(?<=fc-)\w+(?=-button)/g)?.[0]
			if (value) {
				me.set_localStorage_option("workspacecal_initialView", value);
			}
		});
	}
}