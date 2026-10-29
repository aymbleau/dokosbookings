// Copyright (c) 2025, Dokos SAS and contributors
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

function render_raven_status(frm) {
	const field = frm.fields_dict.raven_status_html;
	if (!field) return;

	const onload = frm.doc.__onload || {};
	const available = onload.raven_status === "ok";

	// Without Raven 3, the option cannot be turned on: say what to install first.
	frm.set_df_property("raven_enabled", "read_only", available ? 0 : 1);

	if (!available) {
		field.$wrapper.html(`
			<div class="alert alert-warning">
				${frappe.utils.escape_html(onload.raven_status_message || "")}
			</div>
		`);
		return;
	}

	if (!frm.doc.raven_enabled) {
		field.$wrapper.empty();
		return;
	}

	const limits = [
		__("Members can see the list of all Raven users, with their status and phone number, and who is online."),
		__("Members can see and join Public Raven workspaces. Keep your team workspaces Private."),
		__("Members can send direct messages to any Raven user."),
		__("Turning the option off keeps the access already given to members."),
	];
	field.$wrapper.html(`
		<div class="alert alert-info">
			<p>${__("Members reach the chat from the Chat link of the portal.")}</p>
			<ul>${limits.map((limit) => `<li>${limit}</li>`).join("")}</ul>
		</div>
	`);
}

frappe.ui.form.on("Booking Settings", {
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
		render_weekly_digest_hour_pills(frm);
		render_raven_status(frm);
	},

	raven_enabled(frm) {
		render_raven_status(frm);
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
