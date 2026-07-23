// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

const ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const SHORT_DAYS = [__("Mon"), __("Tue"), __("Wed"), __("Thu"), __("Fri"), __("Sat"), __("Sun")];
const MONTH_NAMES = [
	__("January"), __("February"), __("March"), __("April"),
	__("May"), __("June"), __("July"), __("August"),
	__("September"), __("October"), __("November"), __("December"),
];

function format_date_iso(date) {
	const y = date.getFullYear();
	const m = String(date.getMonth() + 1).padStart(2, "0");
	const d = String(date.getDate()).padStart(2, "0");
	return `${y}-${m}-${d}`;
}

// Parse a "YYYY-MM-DD" string as a local date. `new Date(str)` would read it as UTC
// midnight, which shifts the calendar day in negative-offset timezones; the whole
// calendar keys days locally (see format_date_iso), so parsing must stay local too.
function parse_date_iso(date_key) {
	const [year, month, day] = date_key.split("-").map(Number);
	return new Date(year, month - 1, day);
}

// ─── Slots calendar (FullCalendar weekly view) ──────────────────────────────────

class SlotsCalendar {
	constructor(opts) {
		Object.assign(this, opts);
		this.fc = null;
	}

	render() {
		const field = this.frm.fields_dict.slots_calendar_html;
		if (!field || !field.$wrapper) return;

		if (this.fc) {
			this.fc.destroy();
			this.fc = null;
		}

		this.wrapper = field.$wrapper;
		this.wrapper.empty();

		const toolbar = document.createElement("div");
		toolbar.className = "ba-slots-toolbar";

		const hint = document.createElement("span");
		hint.className = "ba-slots-hint";
		hint.textContent = __("Drag to add slots, click to remove");
		toolbar.appendChild(hint);

		const edit_all_btn = document.createElement("button");
		edit_all_btn.className = "btn btn-xs btn-default";
		edit_all_btn.textContent = __("Setup Schedule");
		edit_all_btn.addEventListener("click", () => this.show_edit_all_dialog());
		toolbar.appendChild(edit_all_btn);
		this.wrapper.append(toolbar);

		this.cal_el = document.createElement("div");
		this.cal_el.className = "ba-fc-wrapper";
		this.wrapper.append(this.cal_el);

		frappe.require("calendar.bundle.js", () => this.init_fc());
	}

	update_events() {
		if (!this.fc) return this.render();
		this.fc.removeAllEvents();
		for (const ev of this.build_events()) {
			this.fc.addEvent(ev);
		}
	}

	get valid_slots() {
		return (this.frm.doc.slots || []).filter((r) => r.day && r.start_time && r.end_time);
	}

	init_fc() {
		const events = this.build_events();

		this.fc = new frappe.FullCalendar(this.cal_el, {
			plugins: frappe.FullCalendar.LimitedPlugins,
			initialView: "timeGridWeek",
			headerToolbar: false,
			allDaySlot: false,
			slotMinTime: "06:00:00",
			slotMaxTime: "24:00:00",
			scrollTime: "08:00:00",
			slotDuration: "01:00:00",
			slotLabelInterval: "01:00:00",
			slotLabelFormat: { hour: "2-digit", minute: "2-digit", hour12: false },
			snapDuration: "00:15:00",
			expandRows: false,
			height: 500,
			dayHeaderFormat: { weekday: "short" },
			nowIndicator: false,
			locale: frappe.boot.lang || "en",
			firstDay: 1,
			editable: true,
			selectable: true,
			selectMirror: true,
			eventResizableFromStart: true,
			eventOverlap: false,
			selectOverlap: false,
			events,

			select: (info) => {
				this.fc.unselect();
				this.fc.addEvent({
					start: info.start,
					end: info.end,
					display: "block",
					...SlotsCalendar.event_colors(0),
					extendedProps: { whole: 0 },
				});
				this.sync_to_child_table();
			},

			eventDrop: () => this.sync_to_child_table(),
			eventResize: () => this.sync_to_child_table(),

			eventClick: (info) => this.show_slot_dialog(info.event),

			eventContent(arg) {
				if (!arg.event.start || !arg.event.end) return { html: "" };
				const start = arg.event.start.toTimeString().slice(0, 5);
				const end = arg.event.end.toTimeString().slice(0, 5);
				const badge = arg.event.extendedProps?.whole
					? `<span class="ba-fc-badge">${__("Whole")}</span>`
					: "";
				return { html: `<div class="ba-fc-event">${start}–${end}${badge}</div>` };
			},
		});
		this.fc.render();
		this.fix_time_axis();
	}

	fix_time_axis() {
		// FC shrinks the time axis column to 1px and hides label content
		this.cal_el.querySelectorAll(".fc-scrollgrid colgroup col:first-child").forEach((col) => {
			col.style.width = "3.5rem";
		});
		this.cal_el.querySelectorAll(".fc-scrollgrid-shrink-frame").forEach((el) => {
			el.style.height = "auto";
		});
		this.cal_el.querySelectorAll(".fc-scrollgrid-shrink-cushion").forEach((el) => {
			el.style.display = "inline";
		});
	}

	sync_to_child_table() {
		const slots = this.fc.getEvents().map((ev) => ({
			day: SlotsCalendar.day_from_fc(ev.start),
			start_time: ev.start.toTimeString().slice(0, 8),
			end_time: ev.end.toTimeString().slice(0, 8),
			whole: ev.extendedProps?.whole ? 1 : 0,
		}));
		this.frm.set_value("slots", slots);
		if (this.on_change) this.on_change();
	}

	show_slot_dialog(event) {
		const start = event.start.toTimeString().slice(0, 5);
		const end = event.end.toTimeString().slice(0, 5);

		const dialog = new frappe.ui.Dialog({
			title: `${start} – ${end}`,
			fields: [
				{
					fieldtype: "Check",
					fieldname: "whole",
					label: __("Whole slot"),
					default: event.extendedProps?.whole ? 1 : 0,
					description: __(
						"Generate one booking slot covering the entire duration of this time slot, instead of filling it with booking slots of a duration determined by UOM conversion factors."
					),
				},
			],
			primary_action_label: __("Apply"),
			primary_action: (values) => {
				const whole = values.whole ? 1 : 0;
				event.setExtendedProp("whole", whole);
				const colors = SlotsCalendar.event_colors(whole);
				event.setProp("backgroundColor", colors.color);
				event.setProp("borderColor", colors.color);
				event.setProp("textColor", colors.textColor);
				dialog.hide();
				this.sync_to_child_table();
			},
			secondary_action_label: __("Remove"),
			secondary_action: () => {
				event.remove();
				dialog.hide();
				this.sync_to_child_table();
			},
		});
		dialog.show();
	}

	static event_colors(whole) {
		return whole
			? {
					color: "var(--surface-green-2, var(--green-100))",
					textColor: "var(--ink-green-8, var(--green-700))",
				}
			: {
					color: "var(--surface-blue-2, var(--blue-100))",
					textColor: "var(--ink-blue-8, var(--blue-700))",
				};
	}

	build_events() {
		const ref_monday = SlotsCalendar.get_reference_monday();
		return this.valid_slots.map((row) => {
			const day_offset = ALL_DAYS.indexOf(row.day);
			if (day_offset < 0) return null;

			const date = new Date(ref_monday);
			date.setDate(date.getDate() + day_offset);
			const date_str = format_date_iso(date);

			return {
				start: `${date_str}T${SlotsCalendar.pad_time(row.start_time)}`,
				end: `${date_str}T${SlotsCalendar.pad_time(row.end_time)}`,
				display: "block",
				...SlotsCalendar.event_colors(row.whole),
				extendedProps: { whole: row.whole ? 1 : 0 },
			};
		}).filter(Boolean);
	}

	show_edit_all_dialog() {
		const current_days = [...new Set(this.valid_slots.map((r) => r.day))];
		const unique_slots = [
			...new Map(
				this.valid_slots.map((r) => [`${r.start_time}|${r.end_time}`, { start_time: r.start_time, end_time: r.end_time }])
			).values(),
		];

		// Preserve the "whole" flag for timeslots that survive an edit unchanged, keyed by time range.
		const whole_by_range = new Map(
			this.valid_slots.filter((r) => r.whole).map((r) => [`${r.start_time}|${r.end_time}`, 1])
		);

		const defaults = {
			days: current_days.length ? current_days : ALL_DAYS.slice(0, 5),
			slots: unique_slots.length
				? unique_slots
				: [
						{ start_time: "08:00", end_time: "12:00" },
						{ start_time: "13:00", end_time: "18:00" },
					],
		};

		const dialog = new frappe.ui.Dialog({
			title: __("Setup Schedule"),
			fields: [
				{
					fieldtype: "MultiCheck",
					fieldname: "days",
					label: __("Days"),
					sort_options: false,
					options: ALL_DAYS.map((day) => ({
						label: __(day),
						value: day,
						checked: defaults.days.includes(day),
					})),
				},
				{ fieldtype: "Section Break" },
				{
					fieldtype: "Table",
					fieldname: "slots",
					label: __("Timeslots"),
					in_place_edit: true,
					fields: [
						{ fieldtype: "Time", fieldname: "start_time", label: __("Start Time"), in_list_view: 1 },
						{ fieldtype: "Time", fieldname: "end_time", label: __("End Time"), in_list_view: 1 },
					],
					data: defaults.slots,
				},
			],
			primary_action_label: __("Apply"),
			primary_action: () => {
				const values = dialog.get_values();
				const slots = (values.days || []).flatMap((day) =>
					(values.slots || []).map((slot) => ({
						day,
						start_time: slot.start_time,
						end_time: slot.end_time,
						whole: whole_by_range.get(`${slot.start_time}|${slot.end_time}`) || 0,
					}))
				);
				this.frm.set_value("slots", slots);
				dialog.hide();
				this.render();
			},
		});
		dialog.show();
	}

	static get_reference_monday() {
		const today = new Date();
		const dow = today.getDay();
		const diff = dow === 0 ? -6 : 1 - dow;
		const monday = new Date(today);
		monday.setDate(today.getDate() + diff);
		monday.setHours(0, 0, 0, 0);
		return monday;
	}

	static day_from_fc(date) {
		const dow = date.getDay();
		const idx = dow === 0 ? 6 : dow - 1;
		return ALL_DAYS[idx];
	}

	static pad_time(t) {
		if (!t) return "00:00:00";
		const parts = t.split(":");
		while (parts.length < 3) parts.push("00");
		return parts.map((p) => p.padStart(2, "0")).join(":");
	}
}

// ─── Exceptions calendar (12-month scrollable view) ─────────────────────────────

class ExceptionsCalendar {
	constructor(opts) {
		Object.assign(this, opts);
	}

	render() {
		const field = this.frm.fields_dict.exceptions_calendar_html;
		if (!field || !field.$wrapper) return;

		this.wrapper = field.$wrapper;
		this.wrapper.empty();
		this.build_dom();
	}

	refresh() {
		if (!this.wrapper || !this.wrapper.find(".ba-exceptions-scroll").length) {
			this.render();
			return;
		}

		const exception_map = this.build_exception_map();
		const available_weekdays = this.get_available_weekdays();
		const today_str = frappe.datetime.get_today();

		this.wrapper.find(".ba-day-cell[data-date]").each(function () {
			const cell = $(this);
			const date_key = cell.attr("data-date");
			const cell_weekday = parseInt(cell.attr("data-weekday"));
			const is_past = date_key < today_str;
			const exc = exception_map[date_key];
			const has_slots = available_weekdays.has(cell_weekday);

			cell.removeClass("ba-day-available ba-day-available-past ba-day-remove ba-day-add");

			if (is_past) {
				if (has_slots) cell.addClass("ba-day-available-past");
			} else if (exc) {
				cell.addClass(exc.type === "Remove" ? "ba-day-remove" : "ba-day-add");
			} else if (has_slots) {
				cell.addClass("ba-day-available");
			}
		});
	}

	build_dom() {
		const exception_map = this.build_exception_map();
		const available_weekdays = this.get_available_weekdays();

		const scroll = document.createElement("div");
		scroll.className = "ba-exceptions-scroll";

		const strip = document.createElement("div");
		strip.className = "ba-exceptions-strip";

		const today = frappe.datetime.get_today();
		const start = new Date(today);

		for (let m = 0; m < 12; m++) {
			const month_date = new Date(start.getFullYear(), start.getMonth() + m, 1);
			strip.appendChild(this.render_month(month_date, today, exception_map, available_weekdays));
		}

		scroll.appendChild(strip);
		this.wrapper.append(scroll);

		const legend = document.createElement("div");
		legend.className = "ba-exceptions-legend";
		for (const [modifier, label] of [
			["available", __("Available")],
			["remove", __("Blocked")],
			["add", __("Added")],
		]) {
			const item = document.createElement("span");
			item.className = "ba-legend-item";
			const swatch = document.createElement("span");
			swatch.className = `ba-legend-swatch ba-legend-${modifier}`;
			item.appendChild(swatch);
			item.append(label);
			legend.appendChild(item);
		}
		this.wrapper.append(legend);
	}

	render_month(month_date, today_str, exception_map, available_weekdays) {
		const block = document.createElement("div");
		block.className = "ba-month-block";

		const title = document.createElement("div");
		title.className = "ba-month-title";
		title.textContent = `${MONTH_NAMES[month_date.getMonth()]} ${month_date.getFullYear()}`;
		block.appendChild(title);

		const grid = document.createElement("div");
		grid.className = "ba-month-grid";

		for (const short_day of SHORT_DAYS) {
			const hdr = document.createElement("div");
			hdr.className = "ba-weekday-header";
			hdr.textContent = short_day;
			grid.appendChild(hdr);
		}

		const first_day = new Date(month_date.getFullYear(), month_date.getMonth(), 1);
		const weekday = (first_day.getDay() + 6) % 7;
		const days_in_month = new Date(month_date.getFullYear(), month_date.getMonth() + 1, 0).getDate();

		for (let i = 0; i < weekday; i++) {
			const empty = document.createElement("div");
			empty.className = "ba-day-cell ba-day-empty-cell";
			grid.appendChild(empty);
		}

		for (let d = 1; d <= days_in_month; d++) {
			const cell_date = new Date(month_date.getFullYear(), month_date.getMonth(), d);
			const date_key = format_date_iso(cell_date);
			const cell_weekday = (cell_date.getDay() + 6) % 7;
			const cell = document.createElement("div");
			cell.className = "ba-day-cell";
			cell.textContent = d;
			cell.setAttribute("data-date", date_key);
			cell.setAttribute("data-weekday", cell_weekday);

			const is_past = date_key < today_str;
			const exc = exception_map[date_key];
			const has_slots = available_weekdays.has(cell_weekday);

			if (is_past) {
				cell.classList.add("ba-day-past");
				if (has_slots) cell.classList.add("ba-day-available-past");
			} else {
				if (exc) {
					cell.classList.add(exc.type === "Remove" ? "ba-day-remove" : "ba-day-add");
				} else if (has_slots) {
					cell.classList.add("ba-day-available");
				}
				if (date_key === today_str) {
					cell.classList.add("ba-day-today");
				}
				cell.addEventListener("click", () => this.toggle_exception(date_key));
			}

			grid.appendChild(cell);
		}

		block.appendChild(grid);
		return block;
	}

	toggle_exception(date_key) {
		// Re-derive current state on every click: the cell listeners are bound once and
		// refresh() only swaps CSS classes, so a captured exception would go stale after
		// the first toggle and re-clicks would keep stacking exceptions instead of freeing the day.
		const existing_exception = this.build_exception_map()[date_key];

		if (existing_exception) {
			const idx = (this.frm.doc.exceptions || []).findIndex((r) => r.name === existing_exception.name);
			if (idx >= 0) {
				this.frm.doc.exceptions.splice(idx, 1);
				this.frm.doc.exceptions.forEach((r, i) => (r.idx = i + 1));
			}
		} else {
			const weekday = (parse_date_iso(date_key).getDay() + 6) % 7;
			const has_slots = this.get_available_weekdays().has(weekday);
			const row = this.frm.add_child("exceptions");
			row.type = has_slots ? "Remove" : "Add";
			row.start_date = date_key;
			row.start_time = "";
			row.end_time = "";
		}

		this.frm.dirty();
		this.frm.refresh_field("exceptions");
		this.refresh();
	}

	build_exception_map() {
		const map = {};
		for (const row of this.frm.doc.exceptions || []) {
			if (row.type !== "Remove" && row.type !== "Add") continue;
			if (!row.start_date) continue;

			const start = parse_date_iso(row.start_date);
			const end = row.end_date ? parse_date_iso(row.end_date) : parse_date_iso(row.start_date);

			for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
				const key = format_date_iso(d);
				map[key] = { type: row.type, name: row.name };
			}
		}
		return map;
	}

	get_available_weekdays() {
		const weekdays = new Set();
		for (const row of this.frm.doc.slots || []) {
			if (!row.day || !row.start_time || !row.end_time) continue;
			const idx = ALL_DAYS.indexOf(row.day);
			if (idx >= 0) weekdays.add(idx);
		}
		return weekdays;
	}
}

// ─── Form events ───────────────────────────────────────────────────────────────

frappe.ui.form.on("Booking Availability", {
	refresh(frm) {
		if (!frm.slots_calendar) {
			frm.exceptions_calendar = new ExceptionsCalendar({ frm });
			frm.slots_calendar = new SlotsCalendar({
				frm,
				on_change: () => frm.exceptions_calendar.refresh(),
			});
			frm.slots_calendar.render();
			frm.exceptions_calendar.render();
		} else {
			frm.slots_calendar.update_events();
			frm.exceptions_calendar.refresh();
		}
	},
});
