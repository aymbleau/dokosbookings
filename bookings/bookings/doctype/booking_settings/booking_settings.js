// Copyright (c) 2025, Dokos SAS and contributors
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
		if (!frappe?.boot?.versions?.bookings) {
			frm.set_intro(
				"Installez l'<a class='underline' href='https://doc.dokos.io/dokos/lieu/reservations/reservations-articles'>application Bookings</a> pour profiter de fonctionnalités avancées de réservations, abonnements, et bien plus.",
				"green"
			);
		}

		if (frm.doc.__onload && frm.doc.__onload.quotation_series) {
			let quotation_series = frm.doc.__onload.quotation_series;
			if (typeof quotation_series === "string") {
				quotation_series = quotation_series.split("\n");
			}
			frm.fields_dict["cart_settings_overrides"].grid.update_docfield_property(
				"quotation_series",
				"options",
				quotation_series
			);
		}

		if (!frm.is_new()) {
			frm.add_custom_button(
				__("Create/Update Role Profile Fields in Customer and Subscription"),
				function () {
					frappe
						.call({
							method: "bookings.bookings.doctype.booking_settings.booking_settings.create_role_profile_fields",
						})
						.then(() => {
							frappe.show_alert({
								message: __(
									"A field called role_profile_name has been created in the Customer and Subscription document types"
								),
								indicator: "green",
							});
						});
				}
			);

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

frappe.ui.form.on("Booking Cart Settings", {
	company(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row && row.company) {
			const is_duplicate = frm.doc.cart_settings_overrides.some((row2) => {
				return row2.company === row.company && row2.name != row.name;
			});
			if (is_duplicate) {
				row.company = "";
				frm.refresh_field("cart_settings_overrides");
				frappe.msgprint({
					title: __("{0} {1} already exists", [__("Company"), row.company]),
					indicator: "orange",
				});
			}
		}
	},
	cart_settings_overrides_add(frm, cdt, cdn) {
		// When adding a row, set the company to the empty string
		const row = locals[cdt][cdn];
		row.company = "";
		row.default_customer_group = "";
		row.quotation_series = "";
		row.price_list = "";
		frm.refresh_field("cart_settings_overrides");
	},
});

frappe.ui.form.on("Booking Units of Measure", {
	unit_of_measure(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.unit_of_measure && frm.doc.minute_uom) {
			frappe
				.call({
					method: "bookings.bookings.doctype.booking_settings.booking_settings.get_duration_for_uom",
					args: {
						uom: row.unit_of_measure,
						minute_uom: frm.doc.minute_uom,
					},
				})
				.then((r) => {
					if (r.message) {
						frappe.model.set_value(cdt, cdn, "duration", r.message);
					}
				});
		}
	},
});

frappe.tour["Booking Settings"] = [
	{
		fieldname: "minute_uom",
		title: __("Minute UOM"),
		description: __("Unit of measure corresponding to one minute"),
	},
	{
		fieldname: "clear_item_booking_draft_duration",
		title: __("Clear bookings in shopping cart after x minutes"),
		description: __(
			"Time interval between the last modification of an resource booking with status 'In Cart' and its automatic deletion."
		),
	},
	{
		fieldname: "enable_simultaneous_booking",
		title: __("Enable simultaneous booking"),
		description: __(
			"Activates the possibility to set a number of allowed simultaneous bookings for each item in the item master data."
		),
	},
	{
		fieldname: "sync_with_google_calendar",
		title: __("Automatically synchronize with Google Calendar"),
		description: __(
			"If checked, items booked on the portal will be automatically synchronized with Google Calendar."
		),
	},
];
