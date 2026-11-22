frappe.ui.form.on("Event", {
	setup(frm) {
		frm.custom_make_buttons = {
			"Resource Booking": "Book a resource",
		};
	},
	refresh(frm) {
		frm.trigger("add_resource_booking_details");
		if (!frm.is_new()) {
			frm.add_custom_button(__("Book a resource"), function () {
				resourceBookingDialog(frm);
			});
			frm.add_custom_button(__("Copy bookings from another event"), function () {
				copyBookingsDialog(frm);
			});
			if (frappe.model.can_read("Event Registration")) {
				frm.add_custom_button(__("Email Registrants"), function () {
					emailRegistrants(frm);
				});
				if (frappe.model.can_write("Event Registration")) {
					frm.add_custom_button(__("Mark Attendance"), function () {
						markAttendanceDialog(frm);
					});
				}
			}
		}

		refresh_intro_header(frm);

		frm.set_query("registration_form", function () {
			return {
				filters: {
					published: 1,
					doc_type: "Event Registration",
				},
			};
		});
	},
	add_resource_booking_details(frm) {
		if (!frappe.model.can_read("Resource Booking")) {
			return;
		}
		frappe.model.with_doctype("Resource Booking", () => {
			frappe.db
				.get_list("Resource Booking", {
					filters: { event: frm.doc.name },
					fields: ["name", "booking_resource", "color", "starts_on", "status"],
				})
				.then((data) => {
					if (data.length) {
						const bookingCards = data.map((d) => {
							let indicator = frappe.get_indicator(d);
							let color =
								indicator && indicator.length
									? frappe.ui.color.get_color(indicator[1])
									: d.color;
							if (Array.isArray(color)) {
								color = color[color.length - 1];
							}
							const $card = $(`
							<div class="item-booking-card">
								<div class="flex align-items-center">
									<div class="left-title">${frappe.datetime
										.obj_to_user(d.starts_on)
										.replace(
											new RegExp("[^.]?" + moment(d.starts_on).format("YYYY") + ".?"),
											""
										)}</div>
									<div class="right-body">
										<div style="color: ${d.color};">${d.booking_resource}</div>
										<div class="small" style="color: ${color};">${__(d.status)}</div>
									</div>
								</div>
							</div>
						`);

							$card.on("click", () => {
								frappe.set_route("Form", "Resource Booking", d.name);
							});

							return $card;
						});
						$(".custom").remove();
						frm.dashboard.add_section(bookingCards).removeClass("form-dashboard-section");
					}
				});
		});
	},
	async venue(frm) {
		if (frm.doc?.published_address || !frm.doc?.venue) return;
		const res = await frappe.db.get_value("Booking Venue", frm.doc.venue, "published_address");
		if (frm.doc?.published_address || !frm.doc?.venue) return;
		const addr = res?.message?.published_address;
		if (addr) {
			frm.set_value("published_address", addr);
		}
	},
	published_address: function (frm) {
		if (frm.doc.published_address) {
			frappe.call({
				method: "frappe.contacts.doctype.address.address.get_address_display",
				args: {
					address_dict: frm.doc.published_address,
				},
				callback: function (r) {
					frm.set_value("address_display", r.message);
				},
			});
		}
		if (!frm.doc.published_address) {
			frm.set_value("address_display", "");
		}
	},
});

const resourceBookingDialog = (frm) => {
	const d = new frappe.ui.form.MultiSelectDialog({
		doctype: "Booking Resource",
		target: "Resource Booking",
		setters: [
			{
				fieldname: "venue",
				fieldtype: "Link",
				options: "Booking Venue",
			},
		],
		primary_action_label: __("Book Resource·s"),
		action: function (selections) {
			if (selections.length === 0) {
				frappe.msgprint(__("Please select at least one resource"));
				return;
			}
			bookResources(frm, selections);
			d.dialog.hide();
		},
	});
};

const copyBookingsDialog = (frm) => {
	const d = new frappe.ui.Dialog({
		title: __("Copy bookings from another event"),
		fields: [
			{
				fieldname: "source_event",
				fieldtype: "Link",
				options: "Event",
				label: __("Event to copy the bookings from"),
				description: __(
					"The resources booked on this event are booked again on the dates of the current event."
				),
				reqd: 1,
				get_query: () => ({ filters: { name: ["!=", frm.doc.name] } }),
			},
		],
		primary_action_label: __("Copy bookings"),
		primary_action: async ({ source_event }) => {
			d.hide();
			await copyBookings(frm, source_event);
		},
	});
	d.show();
};

const copyBookings = async (frm, sourceEvent) => {
	const { copied, skipped } = await frappe.xcall(
		"bookings.bookings.doctype.resource_booking.event_resources.copy_bookings_from_event",
		{ source_event: sourceEvent, target_event: frm.doc.name }
	);
	frm.refresh();

	if (!copied.length && !skipped.length) {
		frappe.msgprint(__("This event has no resource booking to copy."));
		return;
	}

	// Same summary as "Book a resource": one line per resource, with the reason when it was skipped.
	const values = [...copied, ...skipped].map((row) => row.booking_resource);
	const results = [
		...copied.map(() => ({ status: "fulfilled" })),
		...skipped.map((row) => ({ status: "rejected", reason: frappe.utils.escape_html(row.reason) })),
	];
	showBookingSummary(values, results);
};

const bookResources = async (frm, values) => {
	// One failed booking must not stop the others, nor the form refresh.
	const results = await Promise.allSettled(values.map((value) => createResourceBooking(frm, value)));
	frm.refresh();
	showBookingSummary(values, results);
};

const createResourceBooking = (frm, value) => {
	return new Promise((resolve, reject) => {
		frappe.call({
			method: "bookings.bookings.doctype.resource_booking.resource_booking.book_new_slot_from_event",
			args: {
				booking_resource: value,
				start: frm.doc.starts_on,
				end: frm.doc.ends_on,
				status: "Not confirmed",
				event: frm.doc.name,
				all_day: frm.doc.all_day,
			},
			// The summary lists the errors: no separate dialog per resource.
			silent: true,
			callback: (r) => resolve(r.message),
			error: (r) => reject(getServerMessages(r)),
		});
	});
};

const getServerMessages = (r) => {
	try {
		return JSON.parse(r?._server_messages || "[]")
			.map((m) => JSON.parse(m).message)
			.filter(Boolean)
			.join("<br>");
	} catch (e) {
		return "";
	}
};

const showBookingSummary = (values, results) => {
	const booked = [];
	const failed = [];
	results.forEach((result, i) => {
		const resource = frappe.utils.escape_html(values[i]);
		if (result.status === "fulfilled") {
			booked.push(`<li>${resource}</li>`);
		} else {
			const reason = result.reason || __("Unknown error");
			failed.push(`<li>${resource}: ${reason}</li>`);
		}
	});

	if (!failed.length) {
		frappe.show_alert({ message: __("{0} resource·s booked", [booked.length]), indicator: "green" });
		return;
	}

	const message = [];
	if (booked.length) {
		message.push(`<p>${__("Booked resources")}</p><ul>${booked.join("")}</ul>`);
	}
	message.push(`<p>${__("Resources not booked")}</p><ul>${failed.join("")}</ul>`);
	frappe.msgprint({
		title: booked.length ? __("Some resources were not booked") : __("No resource was booked"),
		indicator: booked.length ? "orange" : "red",
		message: message.join(""),
	});
};

const refresh_intro_header = (frm) => {
	if (frm.doc.__islocal) {
		return frm.set_intro("");
	}

	frm.set_intro(__("Loading..."), frm.doc.published && frm.doc.allow_registrations ? "green" : "yellow");

	frappe
		.xcall("bookings.bookings.doctype.event_registration.event.event.get_capacity_info", {
			event: frm.doc.name,
		})
		.then((event_info) => {
			const msg = [];
			let color = "green";

			if (event_info.overbooking) {
				color = "red";
				msg.push(__("This event is overbooked."));
			} else if (!event_info.free) {
				color = "orange";
				msg.push(__("This event is fully booked."));
			}

			if (event_info.current > 0 || event_info.allow_registrations) {
				let count;
				if (event_info.has_limit) {
					count = __("{0}/{1}", [event_info.current, event_info.limit]);
				} else {
					count = event_info.current.toString();
				}
				msg.push(__("{0}: {1}", [__("Registrations", null, "Event"), count]));
			}

			frm.set_intro("");
			return frm.set_intro(msg.join("<br/>"), color);
		});
};

const markAttendanceDialog = async (frm) => {
	if (frm.doc.starts_on && frappe.datetime.str_to_obj(frm.doc.starts_on) > frappe.datetime.now_datetime(true)) {
		frappe.msgprint({
			title: __("Event has not started"),
			message: __(
				"You can only mark attendance once the event has started ({0}).",
				[frappe.datetime.str_to_user(frm.doc.starts_on)]
			),
			indicator: "orange",
		});
		return;
	}

	const roster = await frappe.xcall(
		"bookings.bookings.doctype.event_registration.event_registration.get_attendance_roster",
		{ event: frm.doc.name }
	);
	if (!roster.length) {
		frappe.msgprint(__("No pending registrations to mark attended."));
		return;
	}

	const badge = frm.doc.grants_badge_type;
	const description = badge
		? __("Selected attendees will be granted the <b>{0}</b> badge.", [
				frappe.utils.escape_html(badge),
		  ])
		: __("This event does not grant a badge — attendance will be recorded only.");

	const options = roster.map((reg) => {
		const fullName = [reg.first_name, reg.last_name].filter(Boolean).join(" ").trim();
		const email = reg.email ? ` &lt;${frappe.utils.escape_html(reg.email)}&gt;` : "";
		return {
			label: `${frappe.utils.escape_html(fullName || reg.name)}${email}`,
			value: reg.name,
			checked: 0,
		};
	});

	const d = new frappe.ui.Dialog({
		title: __("Mark Attendance"),
		size: "large",
		fields: [
			{ fieldname: "info", fieldtype: "HTML", options: `<p>${description}</p>` },
			{
				fieldname: "attendees",
				fieldtype: "MultiCheck",
				label: __("Attendees"),
				options: options,
				columns: 2,
				select_all: true,
			},
		],
		primary_action_label: __("Mark Attended"),
		primary_action(values) {
			const selected = values.attendees || [];
			if (!selected.length) {
				frappe.msgprint(__("Select at least one attendee."));
				return;
			}
			frappe.call({
				method: "bookings.bookings.doctype.event_registration.event_registration.bulk_mark_attended",
				args: { event: frm.doc.name, names: selected },
				freeze: true,
				freeze_message: __("Recording attendance..."),
				callback: (r) => {
					const result = r.message || {};
					frappe.show_alert({
						message: __("{0} marked attended — {1} badge(s) granted.", [
							result.marked || 0,
							result.granted || 0,
						]),
						indicator: "green",
					});
					d.hide();
				},
			});
		},
	});
	d.show();
};

const emailRegistrants = async (frm) => {
	const emails = await frappe.xcall(
		"bookings.bookings.doctype.event_registration.event.event.get_registrant_emails",
		{ event: frm.doc.name }
	);

	if (!emails.length) {
		frappe.msgprint(__("No confirmed registrants for this event."));
		return;
	}

	new frappe.views.CommunicationComposer({
		doc: frm.doc,
		frm: frm,
		subject: frm.doc.subject,
		bcc: emails.join(", "),
	});
};

const update_tour_info = (tour_list, lang) => {
	if (tour_list && lang === "*") {
		tour_list.push({
			fieldname: "max_number_of_registrations",
			title: __("Maximum number of participants"),
			description: __("Maximum number of participants"),
		});
	}
};
update_tour_info(frappe.tour["Event"], "*");