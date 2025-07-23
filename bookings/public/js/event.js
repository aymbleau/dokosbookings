frappe.ui.form.on("Event", {
	setup(frm) {
		frm.custom_make_buttons = {
			"Item Booking": "Book an item",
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
		if (!frappe.model.can_read("Item Booking")) {
			return;
		}
		frappe.model.with_doctype("Item Booking", () => {
			frappe.db
				.get_list("Item Booking", {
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
								frappe.set_route("Form", "Item Booking", d.name);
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
