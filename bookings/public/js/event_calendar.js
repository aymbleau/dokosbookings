// Event calendar settings: weekly view, and the booked resources on hover and click.
// This file is appended to other calendar scripts and eval'd: the IIFE keeps its names
// private, and returns the full config object as eval()'s completion value.
(() => {
	const EVENT_RESOURCES_METHOD =
		"bookings.bookings.doctype.resource_booking.event_resources.get_event_resources";
	// Same colors as the Resource Booking list view indicators
	const BOOKING_STATUS_COLORS = {
		Confirmed: "green",
		"Not confirmed": "gray",
		"In cart": "orange",
	};

	return Object.assign(frappe.views.calendar["Event"], {
		options: { initialView: "timeGridWeek" },

		// Booked resources for the hover card, in one call per calendar refresh
		async extend_events(events) {
			const names = [...new Set(events.map((event) => event.name))];
			if (!names.length || !frappe.model.can_read("Resource Booking")) return events;

			const resources = await frappe.xcall(EVENT_RESOURCES_METHOD, { events: names });
			for (const event of events) {
				const bookings = resources[event.name] || [];
				event.resources = [
					...new Set(bookings.map((booking) => booking.booking_resource)),
				];
			}
			return events;
		},

		// Subject, status, resources and preview fields. The time is on the event already; the
		// status dot is color-only, so the status is spelled out.
		get_hover_card(info, calendar) {
			const shown_elsewhere = new Set([
				"subject",
				"starts_on",
				"ends_on",
				"status",
				...Object.values(calendar.field_map),
			]);
			const fieldnames = Object.keys(calendar.preview_fields || {}).filter(
				(fieldname) => !shown_elsewhere.has(fieldname)
			);
			const rows = calendar.get_preview_rows(info, fieldnames);
			rows.unshift(...calendar.get_status_rows(info, rows));

			const resources = info.event.extendedProps.resources || [];
			if (resources.length) {
				rows.unshift({ label: __("Resources"), value: resource_badges(resources) });
			}
			return calendar.make_hover_card(info, rows);
		},

		async get_event_popup_sections(doc) {
			if (!frappe.model.can_read("Resource Booking")) return [];

			const resources = await frappe.xcall(EVENT_RESOURCES_METHOD, { events: [doc.name] });
			const bookings = resources[doc.name] || [];
			return [{ label: __("Resources"), cards: bookings.map(booking_card) }];
		},
	});

	function resource_badges(resources) {
		const template = document.createElement("template");
		template.innerHTML = resources.map((label) => frappe.ui.badge.html({ label })).join("");
		return template.content;
	}

	function booking_card(booking) {
		return {
			doctype: "Resource Booking",
			docname: booking.name,
			title: booking.booking_resource,
			image: booking.image,
			date: format_booking_range(booking),
			status: __(booking.status),
			color: BOOKING_STATUS_COLORS[booking.status],
		};
	}

	function format_booking_range(booking) {
		const formatter = new Intl.DateTimeFormat(frappe.boot.lang, {
			day: "numeric",
			month: "short",
			hour: "2-digit",
			minute: "2-digit",
		});
		const start = frappe.datetime.str_to_obj(booking.starts_on);
		const end = frappe.datetime.str_to_obj(booking.ends_on || booking.starts_on);
		return formatter.formatRange(start, end);
	}
})();
