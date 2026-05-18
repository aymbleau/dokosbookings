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

	// Delegated click handler — attached once per render, navigates to the linked event.
	wrapper.off("click.granting").on("click.granting", "tr[data-href]", function (e) {
		if ($(e.target).closest("a").length) return; // let real links handle their own clicks
		window.location.href = $(this).data("href");
	});

	if (frm.doc.__islocal) {
		wrapper.html(`<p class="text-muted small">${__("Save the badge type to view linked events.")}</p>`);
		return;
	}

	// Load Event meta so frappe.get_indicator can read its `states`.
	frappe.model.with_doctype("Event", () => {
		frappe.db
			.get_list("Event", {
				filters: { grants_badge_type: frm.doc.name },
				fields: ["name", "subject", "starts_on", "status", "published", "docstatus"],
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
						const published_cell = ev.published
							? `<i class="fa fa-check" aria-label="${__("Published")}"></i>`
							: "";
						const [status_label, status_color] =
							frappe.get_indicator({ ...ev, doctype: "Event" }) || [];
						return `
							<tr data-href="${href}" style="cursor: pointer;">
								<td><a href="${href}">${subject}</a></td>
								<td>${starts_on}</td>
								<td style="text-align: center;">${published_cell}</td>
								<td><span class="indicator ${status_color}">${status_label}</span></td>
							</tr>`;
					})
					.join("");

				const label = (text) =>
					`<span class="small" style="color: var(--gray-600);">${text}</span>`;
				wrapper.html(`
					<div class="border rounded overflow-hidden mb-4">
						<table class="table table-sm m-0" style="border-top: 0;">
							<thead style="background-color: var(--subtle-fg);">
								<tr>
									<th style="border-top: 0;">${label(__("Event"))}</th>
									<th style="border-top: 0;">${label(__("Starts On"))}</th>
									<th style="border-top: 0; text-align: center;">${label(__("Published"))}</th>
									<th style="border-top: 0;">${label(__("Status"))}</th>
								</tr>
							</thead>
							<tbody>${rows}</tbody>
						</table>
					</div>
				`);
			});
	});
}
