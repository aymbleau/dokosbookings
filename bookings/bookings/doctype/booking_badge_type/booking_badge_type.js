// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

const GRANTING_EVENTS_LIMIT = 20;

frappe.ui.form.on("Booking Badge Type", {
	refresh(frm) {
		// Hide the LMS course field if Frappe LMS isn't installed on this site.
		const lms_installed = !!(frappe.boot?.versions || {})["lms"];
		frm.toggle_display("lms_course", lms_installed);

		render_granting_events(frm);
	},

	add_granting_event(frm) {
		frappe.new_doc("Event", {
			grants_badge_type: frm.doc.name,
			event_type: "Public",
			published: 1,
			allow_registrations: 1,
		});
	},
});

function render_granting_events(frm) {
	const wrapper = frm.fields_dict.granting_events_html?.$wrapper;
	if (!wrapper) return;

	if (frm.doc.__islocal) {
		wrapper.html(`<p class="text-muted small">${__("Save the badge type to view linked events.")}</p>`);
		return;
	}

	frappe.db
		.get_list("Event", {
			filters: { grants_badge_type: frm.doc.name },
			fields: ["name", "subject", "starts_on", "published", "allow_registrations"],
			order_by: "starts_on asc",
			limit: GRANTING_EVENTS_LIMIT,
		})
		.then((events) => {
			if (!events.length) {
				wrapper.html(
					`<p class="text-muted small">${__("No events grant this badge yet.")}</p>`
				);
				return;
			}

			const rows = events
				.map((ev) => {
					const href = frappe.utils.get_form_link("Event", ev.name);
					const subject = frappe.utils.escape_html(ev.subject || ev.name);
					const starts_on = ev.starts_on
						? frappe.datetime.str_to_user(ev.starts_on)
						: "";
					const status_label = ev.published
						? ev.allow_registrations
							? __("Open for registration")
							: __("Published")
						: __("Draft");
					const status_color = ev.published && ev.allow_registrations ? "green" : "gray";
					return `
						<tr>
							<td><a href="${href}">${subject}</a></td>
							<td>${starts_on}</td>
							<td><span class="indicator ${status_color}">${status_label}</span></td>
						</tr>`;
				})
				.join("");

			wrapper.html(`
				<table class="table table-sm">
					<thead>
						<tr>
							<th>${__("Event")}</th>
							<th>${__("Starts On")}</th>
							<th>${__("Status")}</th>
						</tr>
					</thead>
					<tbody>${rows}</tbody>
				</table>
			`);
		});
}
