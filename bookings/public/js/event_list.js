const _existing_event_listview = frappe.listview_settings["Event"] || {};
const _existing_refresh = _existing_event_listview.refresh;

frappe.listview_settings["Event"] = Object.assign(_existing_event_listview, {
	refresh(listview) {
		if (_existing_refresh) {
			_existing_refresh.call(this, listview);
		}

		if (frappe.user_roles.includes("System Manager")) {
			listview.page.add_inner_button(__("Configure Weekly Digest"), () => {
				open_weekly_digest_dialog();
			});
		}
	},
});

function open_weekly_digest_dialog() {
	frappe.db
		.get_value("Booking Settings", "Booking Settings", [
			"weekly_digest_enabled",
			"weekly_digest_weeks_ahead",
			"weekly_digest_week_day",
			"weekly_digest_day_hour",
			"weekly_digest_recipient_type",
			"weekly_digest_role",
			"weekly_digest_email_group",
		])
		.then(({ message: s }) => {
			const d = new frappe.ui.Dialog({
				title: __("Weekly Events Digest"),
				fields: [
					{
						fieldtype: "HTML",
						fieldname: "digest_intro",
					},
					{
						fieldtype: "Check",
						fieldname: "weekly_digest_enabled",
						label: __("Enable Weekly Events Digest"),
					},
					{
						fieldtype: "Section Break",
						label: __("Scope"),
						depends_on: "weekly_digest_enabled",
					},
					{
						fieldtype: "Int",
						fieldname: "weekly_digest_weeks_ahead",
						label: __("Weeks ahead"),
						description: __("Number of upcoming weeks to include in each digest"),
					},
					{
						fieldtype: "Select",
						fieldname: "weekly_digest_week_day",
						label: __("Day of week"),
						default: "Monday",
						options: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
						description: __("Day of the week for sending the digest"),
					},
					{
						fieldtype: "Time",
						fieldname: "weekly_digest_day_hour",
						label: __("Hour of day"),
						default: "09:00:00",
						description: __("Hour of day for sending the digest"),
					},
					{
						fieldtype: "Section Break",
						label: __("Recipients"),
						depends_on: "weekly_digest_enabled",
					},
					{
						fieldtype: "Select",
						fieldname: "weekly_digest_recipient_type",
						label: __("Send To"),
						options: ["Role", "Email Group"],
					},
					{
						fieldtype: "Column Break",
					},
					{
						fieldtype: "Link",
						fieldname: "weekly_digest_role",
						label: __("Role"),
						options: "Role",
						depends_on: "eval:doc.weekly_digest_recipient_type=='Role'",
					},
					{
						fieldtype: "Link",
						fieldname: "weekly_digest_email_group",
						label: __("Email Group"),
						options: "Email Group",
						depends_on: "eval:doc.weekly_digest_recipient_type=='Email Group'",
					},
				],
				primary_action_label: __("Save"),
				primary_action(values) {
					frappe
						.call({
							method: "frappe.client.set_value",
							args: {
								doctype: "Booking Settings",
								name: "Booking Settings",
								fieldname: {
									weekly_digest_enabled: values.weekly_digest_enabled ? 1 : 0,
									weekly_digest_weeks_ahead: values.weekly_digest_weeks_ahead || 1,
									weekly_digest_week_day: values.weekly_digest_week_day,
									weekly_digest_day_hour: values.weekly_digest_day_hour,
									weekly_digest_recipient_type: values.weekly_digest_recipient_type,
									weekly_digest_role: values.weekly_digest_role || "",
									weekly_digest_email_group: values.weekly_digest_email_group || "",
								},
							},
						})
						.then(() => {
							frappe.show_alert({
								message: __("Weekly digest settings saved"),
								indicator: "green",
							});
							d.hide();
						});
				},
			});

			// Intro banner — styled via _weekly_digest.scss
			d.fields_dict.digest_intro.$wrapper.html(`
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
					</div>
				</div>
			`);

			// Scope dialog-level overrides without affecting other modals
			d.$wrapper.addClass("weekly-digest-modal");

			// Populate with current saved values
			d.set_values({
				weekly_digest_enabled: s?.weekly_digest_enabled || 0,
				weekly_digest_weeks_ahead: s?.weekly_digest_weeks_ahead || 1,
				weekly_digest_week_day: s?.weekly_digest_week_day || "Monday",
				weekly_digest_day_hour: s?.weekly_digest_day_hour || "09:00:00",
				weekly_digest_recipient_type: s?.weekly_digest_recipient_type || "Role",
				weekly_digest_role: s?.weekly_digest_role || "",
				weekly_digest_email_group: s?.weekly_digest_email_group || "",
			});

			d.show();

			const DIGEST_HOURS = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20];
			const time_field = d.fields_dict.weekly_digest_day_hour;
			time_field.$input[0].style.display = "none";

			function render_digest_hour_pills(selected) {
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
						d.set_value("weekly_digest_day_hour", `${String(h).padStart(2, "0")}:00:00`);
						render_digest_hour_pills(h);
					});
					container.appendChild(btn);
				});

				wrapper.appendChild(container);
			}

			const init_hour = parseInt((s?.weekly_digest_day_hour || "09:00:00").split(":")[0]);
			render_digest_hour_pills(init_hour);
		});
}
