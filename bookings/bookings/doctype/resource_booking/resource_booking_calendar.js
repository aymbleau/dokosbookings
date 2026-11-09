// Copyright (c) 2019, Dokos SAS and Contributors
// License: See license.txt

frappe.views.calendar["Resource Booking"] = {
	field_map: {
		start: "starts_on",
		end: "ends_on",
		id: "name",
		title: "title",
		allDay: "all_day",
		rrule: "rrule",
		color: "color",
		status: "status",
		doctype: "doctype",
		booking_resource: "booking_resource",
		notes: "notes",
	},
	status_color: {
		"In cart": "orange",
		"Not confirmed": "darkgrey",
		Confirmed: "green",
		Cancelled: "red",
	},
	is_tentative_event: (event) => event.status === "Not confirmed",
	//filters: [["Resource Booking", "status", "!=", "Cancelled"]],
	options: {
		initialView: "timeGridWeek",
		slotDuration: "01:00:00",
	},
	planning_options: {
		initialView: "resourceTimelineWeek",
		slotMinWidth: 40,
		slotMinTime: "09:00:00",
		slotMaxTime: "18:00:00",
		eventMinWidth: 0,
	},
	get_events_method: "bookings.bookings.doctype.resource_booking.resource_booking.get_events_for_calendar",
	get_resources_method: "bookings.bookings.doctype.resource_booking.resource_booking.get_resource_ids_for_planning",
	default_resource: "booking_resource",
	calendar_print_config: {
		no_title: false,
		shown_filter: "booking_resource",
		Planning: {
			no_title: false,
			shown_filter: null,
		},
	},
	resourceView: {
		eventDidMount: (view, info) => {
			const doctype = info.event.extendedProps.doctype ?? "Resource Booking";
			const docname = info.event.extendedProps.name;
			info.el.dataset.doctype = doctype;
			info.el.dataset.name = docname;
			return true;
		},
		resourceCellContent: (view, arg) => {
			if (view.resource !== "booking_resource") return;

			const title = document.createElement("a");
			const capa = document.createElement("div");
			const nextAvail = document.createElement("div");
			nextAvail.classList.add("text-muted", "small");

			title.textContent = arg.resource.title;
			title.href = frappe.utils.get_form_link("Booking Resource", arg.resource.id);
			nextAvail.innerHTML = "&nbsp;";
			capa.innerHTML = `<span class=text-muted>${__("Loading...")}</span>`;

			const clear = () => {
				capa.innerHTML = "";
				nextAvail.innerHTML = "";
			};

			const load = async () => {
				const resource = arg.resource.id;
				if (resource === "null") {
					return clear();
				}
				// const doc = await frappe.model.with_doc("Item", item_code);
				const now = frappe.datetime.now_date();
				const avails = await frappe.call(
					"bookings.bookings.doctype.resource_booking.resource_booking.get_availabilities",
					{
						start: now,
						end: frappe.datetime.add_days(now, 7),
						resource: resource,
						uom: "",
						user: "*",
						limit: 24,
					}
				);

				const current = await frappe.xcall(
					"bookings.bookings.doctype.resource_booking.resource_booking.get_booking_count",
					{ resource: resource }
				);

				clear();

				avails?.message?.sort((a, b) => {
					return String(a.start || a.starts_on).localeCompare(b.start || b.starts_on);
				});
				const availability = avails?.message?.find((a) => a.status === "available");
				let formatted = "";
				if (availability) {
					const start = frappe.datetime.convert_to_system_tz(
						availability.start || availability.starts_on
					);
					const formattedDate = frappe.format(start, { fieldtype: "Datetime" });
					formatted = formattedDate;
				} else {
					formatted = __("Unavailable");
				}
				nextAvail.textContent = formatted;

				if (current) {
					let color = "green";
					if (current.current >= current.capacity) {
						color = "red";
					} else if (current.current >= current.capacity * 0.8) {
						color = "yellow";
					}
					capa.innerHTML = `<div class="indicator-pill whitespace-nowrap small no-indicator-dot user-select-none ${color}">
						${frappe.utils.icon("users", "xs")}
						&nbsp;
						${current.current} / ${current.capacity}
					</div>`;
				}
			};

			load();
			return { domNodes: [title, capa, nextAvail] };
		},
	},
};

frappe.realtime.off("booking_overlap");
frappe.realtime.on("booking_overlap", () => {
	frappe.show_alert({
		message: __("This resource booking is overlapping with another resource booking for the same item"),
		indicator: "orange",
	});
});
