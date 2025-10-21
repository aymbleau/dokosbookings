frappe.ui.form.on("Item", {
	setup(frm) {
		frm.set_query("google_calendar", function () {
			return {
				filters: {
					reference_document: "Resource Booking",
				},
			};
		});

		frm.set_query("booked_item", function () {
			return {
				filters: {
					enable_item_booking: 1,
				},
			};
		});
	},

	refresh(frm) {
		if (frm.doc.enable_item_booking) {
			frappe.db.get_value("Booking Resource", {"item": frm.doc.name}, "name", (r) => {
				if (r && r.name) {
					frm.set_df_property("description", "read_only", 1);
					const link = frappe.utils.get_form_link("Booking Resource", r.name, true)
					frm.set_df_property("description", "description", `${__("You can edit this description in the booking resource linked to this item")}: ${link}`);
				}
			})
		}

		frm.trigger("toggle_simultaneous_bookings");
	},

	enable_item_booking(frm) {
		frm.trigger("toggle_simultaneous_bookings");
		if (frm.doc.enable_item_booking) {
			frm.set_value("is_stock_item", 0);
			frm.set_value("include_item_in_manufacturing", 0);
		}
	},

	async toggle_simultaneous_bookings(frm) {
		frm.trigger("refresh_item_booking_note");
	},

	simultaneous_bookings_allowed(frm) {
		frm.trigger("refresh_item_booking_note");
		const field = frm.fields_dict.simultaneous_bookings_allowed;
		const df = field.df;
		if (frm.doc.enable_item_booking && !df.hidden && frm.doc.simultaneous_bookings_allowed <= 0) {
			frm.set_df_property("simultaneous_bookings_allowed", "invalid", 1);
			field.set_invalid();

			const label = __(df.label || df.fieldname);
			const minValue = 0;
			frappe.msgprint(__("{0} must be greater than {1}", [label, minValue]));
		}
	},

	async refresh_item_booking_note(frm) {
		let state = "hide-note";
		if (frm.doc.enable_item_booking) {
			state = "show-note";
			if (frm.doc.simultaneous_bookings_allowed > 1) {
				const setting = await frappe.xcall(
					"bookings.bookings.doctype.venue_settings.venue_settings.simultaneous_booking_enabled"
				);
				if (!setting) {
					state = "show-warning";
				}
			}
		}

		const field = cur_frm.fields_dict.simultaneous_bookings_allowed;
		if (state === "hide-note") {
			field.set_description("");
		} else if (state === "show-note") {
			const msg = [
				__("Note: {0}", [
					__(
						"You can set up subscriptions to automatically decrease the availability of booked items."
					),
				]),
				__("For more information, {0}.", [
					`<a target=_blank href="https://doc.dokos.io/dokos/lieu/abonnement-reservation">${__(
						"Documentation"
					)}</a>`,
				]),
			].join(" ");
			const desc = `<div class="d-block alert alert-warning" style="--icon-stroke:currentColor;">
				${frappe.utils.icon("small-message", "sm")}
				${msg}
			</div>`;
			field.set_description(desc);
		} else if (state === "show-warning") {
			const msg = __("Please enable simultaneous resource bookings in Venue Settings.");
			const href = frappe.utils.get_form_link("Venue Settings", "Venue Settings");
			const desc = `<a class="d-block alert alert-danger" style="--icon-stroke: currentColor;" href="${href}">
				${frappe.utils.icon("uil uil-exclamation-triangle", "sm")}
				${msg}
			</a>`;
			field.set_description(desc);
		}
	},

	show_in_website(frm) {
		frm.trigger("toggle_simultaneous_bookings");
	},
})