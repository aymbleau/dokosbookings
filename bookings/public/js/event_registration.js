frappe.ui.form.on("Event Registration", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;
		if (frm.doc.attended) {
			frm.dashboard.set_headline_alert(__("Marked attended."), "green");
			return;
		}

		frm.page.set_primary_action(__("Mark Attended"), () => {
			confirmAndMarkAttended(frm);
		});
	},
});

const confirmAndMarkAttended = async (frm) => {
	const grants = await frappe.db.get_value("Event", frm.doc.event, "grants_badge_type");
	const badge = grants?.message?.grants_badge_type;
	const who = frm.doc.user || frm.doc.email || frm.doc.name;

	const msg = badge
		? __('Confirm that <b>{0}</b> attended this event? They will be granted the <b>{1}</b> badge.', [
				frappe.utils.escape_html(who),
				frappe.utils.escape_html(badge),
		  ])
		: __("Confirm that <b>{0}</b> attended this event?", [frappe.utils.escape_html(who)]);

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
						message: __("Attendance recorded — badge granted ({0}).", [result.granted_badge]),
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
