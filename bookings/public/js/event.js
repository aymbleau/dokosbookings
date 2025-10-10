frappe.ui.form.on("Event", {
	setup(frm) {
		frm.custom_make_buttons = {
			"Resource Booking": "Book an item",
		};
	},
	refresh(frm) {
		frm.trigger("add_item_booking_details");
		if (!frm.is_new()) {
			frm.add_custom_button(__("Book an item"), function () {
				itemBookingDialog(frm);
			});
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
	add_item_booking_details(frm) {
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
						const item_booking_section = data.map((d) => {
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
						frm.dashboard.add_section(item_booking_section).removeClass("form-dashboard-section");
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

const itemBookingDialog = (frm) => {
	const d = new frappe.ui.form.MultiSelectDialog({
		doctype: "Item",
		target: "Resource Booking",
		setters: [
			{
				fieldname: "item_name",
				fieldtype: "Data",
				hidden: 1,
			},
			{
				fieldname: "enable_item_booking",
				fieldtype: "Check",
				value: 1,
				hidden: 1,
			},
		],
		primary_action_label: __("Book Item·s"),
		action: function (selections) {
			const values = selections;
			if (values.length === 0) {
				frappe.msgprint(__("Please select at least one item"));
				return;
			}
			book_items(frm, values);
			d.dialog.hide();
		},
	});
};

const book_items = (frm, values) => {
	const promises = [];
	values.forEach((value) => {
		promises.push(new_booking(frm, value));
	});

	Promise.all(promises).then((r) => {
		frm.refresh();
	});
};

const new_booking = (frm, value) => {
	return frappe.xcall("bookings.bookings.doctype.resource_booking.resource_booking.book_new_slot_from_event", {
		item: value,
		start: frm.doc.starts_on,
		end: frm.doc.ends_on,
		status: "Not confirmed",
		event: frm.doc.name,
		all_day: frm.doc.all_day,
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