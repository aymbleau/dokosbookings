frappe.ui.form.on("Event Registration", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;
		if (frm.doc.attended) {
			frm.dashboard.set_headline_alert(__("Marked attended."), "green");
			return;
		}

		frm.add_custom_button(__("Mark Attended"), () => {
			confirmAndMarkAttended(frm);
		}).removeClass("btn-default").addClass("btn-primary");
	},
});

const escapeHtml = (s) => frappe.utils.escape_html(String(s ?? ""));

const confirmAndMarkAttended = async (frm) => {
	const preview = await frappe.xcall(
		"bookings.bookings.doctype.event_registration.event_registration.get_attendance_preview",
		{ name: frm.doc.name }
	);

	if (preview.event_in_future) {
		frappe.msgprint({
			title: __("Event has not started"),
			message: __(
				"You can only mark attendance once the event has started ({0}).",
				[frappe.datetime.str_to_user(preview.starts_on)]
			),
			indicator: "orange",
		});
		return;
	}

	const who = escapeHtml(preview.registrant);
	const msg = preview.badge
		? __('Confirm that <b>{0}</b> attended this event? They will be granted the <b>{1}</b> badge.', [
				who,
				escapeHtml(preview.badge),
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
