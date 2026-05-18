// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Event Registration", {
	onload(frm) {
		frm.ignore_doctypes_on_cancel_all = ["Sales Invoice", "Archived Document"];
	},
	refresh(frm) {
		if (!frm.doc.__islocal && frm.doc.amount) {
			// Registration is created and payable

			const is_cancelled = frm.doc.docstatus == 2;
			const is_unpaid = frm.doc.payment_status.match(/^(|Unpaid|Pending)$/);
			const is_paid = frm.doc.payment_status === "Paid";

			if (!is_cancelled && is_unpaid) {
				// Registration is not yet paid, so an invoice can be created.
				const msg = __("Submit then create draft invoice", null, "Event Registration");
				frm.page.set_primary_action(msg, () => {
					frappe.model.open_mapped_doc({
						method: "bookings.bookings.doctype.event_registration.event_registration.submit_then_make_invoice",
						frm: frm,
					});
				});
			}

			if (is_cancelled && is_paid) {
				// Registration was paid by the client, but then cancelled
				const msg = __("Mark as {0}", [__("Refunded", null, "Event Registration")]);
				frm.add_custom_button(msg, () => {
					return frappe
						.call(
							"bookings.bookings.doctype.event_registration.event_registration.mark_as_refunded",
							{ name: frm.doc.name }
						)
						.then(() => {
							frm.reload_doc();
						});
				});
			}

			frm.trigger("show_linked_invoices");
		}

		if (frm.doc.docstatus === 1) {
			if (frm.doc.attended) {
				frm.dashboard.set_headline_alert(__("Marked attended."), "green");
			} else {
				frm.add_custom_button(__("Mark Attended"), () => {
					confirmAndMarkAttended(frm);
				}).removeClass("btn-default").addClass("btn-primary");
			}
		}
	},
	show_linked_invoices(frm) {
		frappe
			.call("bookings.bookings.doctype.event_registration.event_registration.get_linked_invoices", {
				name: frm.doc.name,
			})
			.then((r) => {
				if (r.exc || !r.message || !r.message.length) return;

				const div = document.createElement("div");
				Object.assign(div.style, {
					display: "flex",
					flexDirection: "column",
				});
				for (const obj of r.message) {
					if (!obj || !("doctype" in obj) || !("name" in obj)) {
						console.warn("Invalid value:", obj);
						continue;
					}

					const href = frappe.utils.get_form_link(obj.doctype, obj.name, false /* no html */);
					const row = document.createElement("a");
					row.style.display = "block";
					row.append(__(obj.doctype, null, obj.doctype), " · ", obj.name);
					row.setAttribute("href", href);
					div.appendChild(row);
				}
				const html = div.innerHTML;
				cur_frm.dashboard.add_section(html, __("Invoices"));
			});
	},
});

const escapeHtml = (s) => frappe.utils.escape_html(String(s ?? ""));

const confirmAndMarkAttended = async (frm) => {
	const event_info = await frappe.db.get_value("Event", frm.doc.event, [
		"starts_on",
		"grants_badge_type",
	]);
	const { starts_on, grants_badge_type } = event_info?.message || {};

	if (starts_on && frappe.datetime.str_to_obj(starts_on) > frappe.datetime.now_datetime(true)) {
		frappe.msgprint({
			title: __("Event has not started"),
			message: __("You can only mark attendance once the event has started ({0}).", [
				frappe.datetime.str_to_user(starts_on),
			]),
			indicator: "orange",
		});
		return;
	}

	const who = escapeHtml(frm.doc.user || frm.doc.email || frm.doc.name);
	const msg = grants_badge_type
		? __('Confirm that <b>{0}</b> attended this event? They will be granted the <b>{1}</b> badge.', [
				who,
				escapeHtml(grants_badge_type),
		  ])
		: __("Confirm that <b>{0}</b> attended this event?", [who]);

	frappe.confirm(msg, () => {
		frappe.call({
			method: "bookings.bookings.doctype.event_registration.event_registration.mark_attended",
			args: { name: frm.doc.name },
			freeze: true,
			freeze_message: __("Recording attendance..."),
			callback: (r) => {
				const result = r.message || {};
				if (result.granted_badge) {
					frappe.show_alert({
						message: __("Attendance recorded — badge granted ({0}).", [
							escapeHtml(result.granted_badge),
						]),
						indicator: "green",
					});
				} else {
					frappe.show_alert({
						message: __("Attendance recorded."),
						indicator: "green",
					});
				}
				frm.reload_doc();
			},
		});
	});
};

frappe.tour["Event Registration"] = [
	{
		fieldname: "first_name",
		title: __("First name"),
		description: __("Indicate the first name of the person registering for the event."),
	},
	{
		fieldname: "last_name",
		title: __("Last name"),
		description: __("Indicate the last name of the person registering for the event."),
	},
	{
		fieldname: "email",
		title: __("Email"),
		description: __("Enter the email of the person registering for the event."),
	},
	{
		fieldname: "mobile_number",
		title: __("Mobile number"),
		description: __("Enter the mobile number of the person registering for the event."),
	},
	{
		fieldname: "event",
		title: __("event"),
		description: __("Choose the event that is relevant to the person's registration."),
	},
	{
		fieldname: "user",
		title: __("User"),
		description: __("Choose the user that is relevant to the person's registration."),
	},
	{
		fieldname: "contact",
		title: __("Contact"),
		description: __(
			"The contact will be assigned automatically if you have already set a user. However, you can also select a contact directly instead of a user."
		),
	},
];
