// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

const DIGEST_HOURS = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20];

function render_weekly_digest_hour_pills(frm) {
	const time_field = frm.get_field("weekly_digest_day_hour");
	if (!time_field?.$input) return;

	time_field.$input[0].style.display = "none";

	const selected = parseInt((frm.doc.weekly_digest_day_hour || "09:00:00").split(":")[0]);
	const wrapper = time_field.$wrapper[0];
	wrapper.querySelector(".hour-pill-selector")?.remove();

	const container = document.createElement("div");
	container.className = "hour-pill-selector";

	DIGEST_HOURS.forEach(h => {
		const btn = document.createElement("button");
		btn.type = "button";
		btn.className = `hour-pill${h === selected ? " active" : ""}`;
		btn.textContent = `${String(h).padStart(2, "0")}:00`;
		btn.addEventListener("click", () => {
			frm.doc.weekly_digest_day_hour = `${String(h).padStart(2, "0")}:00:00`;
			frm.dirty();
			render_weekly_digest_hour_pills(frm);
		});
		container.appendChild(btn);
	});

	wrapper.appendChild(container);
}

function render_weekly_digest_banner(frm) {
	const field = frm.fields_dict.weekly_digest_banner_html;
	if (!field) return;

	const enabled = !!frm.doc.weekly_digest_enabled;
	const indicatorColor = enabled ? "green" : "gray";
	const statusLabel = enabled ? __("Active") : __("Inactive");

	field.$wrapper.html(`
		<div class="weekly-digest-banner">
			<div class="weekly-digest-banner__icon">
				${frappe.utils.icon("mail", "md")}
			</div>
			<div class="weekly-digest-banner__body">
				<div class="weekly-digest-banner__title">
					${__("Automated weekly summary")}
				</div>
				<div class="weekly-digest-banner__desc">
					${__("Sends a consolidated list of upcoming public events every week to the configured role or email group.")}
				</div>
				<span class="indicator-pill ${indicatorColor}">${statusLabel}</span>
			</div>
		</div>
	`);
}

frappe.ui.form.on("Booking Settings", {
	refresh: function (frm) {
		if (!frm.is_new()) {
			if (frappe.user_roles.includes("System Manager")) {
				frm.add_custom_button(
					__("Preview"),
					() => {
						frappe
							.call({
								method: "bookings.bookings.doctype.booking_settings.booking_settings.get_weekly_event_digest_preview",
								freeze: true,
								freeze_message: __("Loading preview…"),
							})
							.then((r) => {
								if (!r.message) {
									frappe.msgprint(__("No upcoming public events to preview."));
									return;
								}
								const d = new frappe.ui.Dialog({
									title: __("Weekly Digest Preview"),
									size: "large",
								});
								d.$body
									.css({ padding: "0", background: "#f5f5f5" })
									.html(`<div style="padding: 24px;">${r.message}</div>`);
								d.show();
							});
					},
					__("Weekly Digest")
				);

				if (frm.doc.weekly_digest_enabled) {
					frm.add_custom_button(
						__("Send Now"),
						() => {
							frappe.confirm(
								__("Send the weekly digest email now to all configured recipients?"),
								() => {
									frappe
										.call({
											method: "bookings.bookings.doctype.booking_settings.booking_settings.test_weekly_event_digest",
										})
										.then(() => {
											frappe.show_alert({
												message: __("Weekly digest sent successfully"),
												indicator: "green",
											});
										});
								}
							);
						},
						__("Weekly Digest")
					);
				}
			}
		}

		render_weekly_digest_banner(frm);
		render_weekly_digest_hour_pills(frm);
	},

	weekly_digest_enabled(frm) {
		render_weekly_digest_banner(frm);
	},
});

