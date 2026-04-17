// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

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
	onload(frm) {
		// Hides the minutes from the weekly digest time picker
		setTimeout(() => {
			const time_field = frm.get_field("weekly_digest_day_hour");
			if (time_field && time_field.datepicker) {
				time_field.datepicker.update({
					timeFormat: "hh:00:00",
					minutesStep: 60
				});
				
				if (!document.getElementById("weekly-digest-time-style")) {
					const style = document.createElement("style");
					style.id = "weekly-digest-time-style";
					style.innerHTML = `
						.weekly-digest-modal-active .datepicker .datepicker--time-row:nth-child(2),
						.weekly-digest-modal-active .datepicker .datepicker--time-current-minutes,
						.weekly-digest-modal-active .datepicker .datepicker--time-current-colon {
							display: none !important;
						}
					`;
					document.head.appendChild(style);
				}

				const toggle_css = () => document.body.classList.add("weekly-digest-modal-active");
				time_field.$input.on("focus", toggle_css);
				time_field.$input.on("click", toggle_css);
				
				const original_onHide = time_field.datepicker.opts.onHide;
				time_field.datepicker.opts.onHide = function(dp, animationCompleted) {
					document.body.classList.remove("weekly-digest-modal-active");
					if (original_onHide) original_onHide(dp, animationCompleted);
				};
			}
		}, 500);
	},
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
	},

	weekly_digest_enabled(frm) {
		render_weekly_digest_banner(frm);
	},
});

