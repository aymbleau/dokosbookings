frappe.provide("bookings.ui");

/**
 * Adds a "Linked Bookings" button to the form if there are associated resource bookings.
 * Clicking the button opens a dialog displaying the details of these bookings.
 * 
 * @param {Object} frm - The current Frappe form object.
 */
bookings.ui.display_booking_details = (frm) => {
	const booking_names = get_unique_booking_names(frm);

	if (booking_names.length === 0) return;

	frm.add_custom_button(__("Linked Bookings"), () => {
		show_linked_bookings_dialog(booking_names);
	});
};

/**
 * Extracts unique resource booking names from the form's items.
 * 
 * @param {Object} frm - The current Frappe form object.
 * @returns {Array<string>} An array of unique booking names.
 */
function get_unique_booking_names(frm) {
	const booking_names = frm.doc.items
		.filter((item) => item.resource_booking)
		.map((item) => item.resource_booking);

	return [...new Set(booking_names)];
}

/**
 * Creates and shows a dialog to display linked bookings.
 * 
 * @param {Array<string>} booking_names - The list of booking names to fetch and display.
 */
function show_linked_bookings_dialog(booking_names) {
	const dialog = new frappe.ui.Dialog({
		title: __("Linked Bookings"),
		fields: [
			{
				fieldtype: "HTML",
				fieldname: "bookings_html",
			},
		],
	});

	dialog.show();
	set_dialog_loading_state(dialog);

	frappe.model.with_doctype("Resource Booking", () => {
		fetch_and_render_bookings(dialog, booking_names);
	});
}

/**
 * Sets the dialog HTML wrapper to a loading state.
 * 
 * @param {Object} dialog - The Frappe dialog object.
 */
function set_dialog_loading_state(dialog) {
	dialog.fields_dict.bookings_html.$wrapper.html(`<div class="text-muted">${__("Loading...")}</div>`);
}

/**
 * Fetches booking documents and renders them inside the dialog.
 * 
 * @param {Object} dialog - The Frappe dialog object.
 * @param {Array<string>} booking_names - The list of booking names to fetch.
 */
function fetch_and_render_bookings(dialog, booking_names) {
	const preview_fields = frappe.meta.get_docfields("Resource Booking").filter((df) => df.in_preview);
	const fetch_fields = get_fetch_fields(preview_fields);

	frappe.db
		.get_list("Resource Booking", {
			filters: { name: ["in", booking_names] },
			fields: fetch_fields
		})
		.then((bookings) => {
			const html = render_bookings_list(bookings, preview_fields);
			dialog.fields_dict.bookings_html.$wrapper.html(html);
		});
}

/**
 * Compiles the list of fields to fetch from the database.
 * 
 * @param {Array<Object>} preview_fields - Fields marked as in_preview.
 * @returns {Array<string>} An array of fieldnames to fetch.
 */
function get_fetch_fields(preview_fields) {
	const base_fields = ["name", "booking_resource", "starts_on", "ends_on", "user", "notes", "status", "party_name", "party_type"];
	const all_fields = [...base_fields, ...preview_fields.map(df => df.fieldname)];
	return [...new Set(all_fields)];
}

/**
 * Renders the HTML for the list of bookings.
 * 
 * @param {Array<Object>} bookings - The fetched booking documents.
 * @param {Array<Object>} preview_fields - Fields marked as in_preview to display.
 * @returns {string} The generated HTML string.
 */
function render_bookings_list(bookings, preview_fields) {
	if (!bookings || bookings.length === 0) {
		return `<div class="text-muted">${__("No linked bookings found.")}</div>`;
	}

	const cards_html = bookings.map(doc => render_booking_card(doc, preview_fields)).join("");
	return `<div class="bookings-list">${cards_html}</div>`;
}

/**
 * Renders the HTML for a single booking card.
 * 
 * @param {Object} doc - The booking document.
 * @param {Array<Object>} preview_fields - Fields marked as in_preview to display.
 * @returns {string} The generated HTML string for the booking card.
 */
function render_booking_card(doc, preview_fields) {
	let dates = "";
	if (doc.starts_on && doc.ends_on) {
		const start_date = frappe.datetime.str_to_user(doc.starts_on.split(" ")[0]);
		const end_date = frappe.datetime.str_to_user(doc.ends_on.split(" ")[0]);
		const start_time = doc.starts_on.split(" ")[1] ? doc.starts_on.split(" ")[1].substring(0, 5) : "";
		const end_time = doc.ends_on.split(" ")[1] ? doc.ends_on.split(" ")[1].substring(0, 5) : "";

		if (start_date === end_date) {
			dates = `${start_date} ${start_time} - ${end_time}`;
		} else {
			dates = `${start_date} ${start_time} - ${end_date} ${end_time}`;
		}
	} else {
		dates = `${frappe.datetime.obj_to_user(doc.starts_on)} - ${frappe.datetime.obj_to_user(doc.ends_on)}`;
	}
	
	const details_html = render_booking_details(doc, preview_fields);

	let status_badge = "";
	if (doc.status) {
		const color = get_status_color(doc.status);
		status_badge = `<span class="indicator-pill ${color}">${__(doc.status)}</span>`;
	}

	return `
		<div class="booking-card" style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 12px; margin-bottom: 12px; background: var(--card-bg); display: flex; flex-direction: column;">
			<div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 4px;">
				<h5 style="margin: 0; line-height: 1.4;">
					<strong>${doc.booking_resource}</strong> <span class="text-muted text-sm">(${doc.name})</span>
				</h5>
				
				<div class="text-muted text-sm" style="display: flex; align-items: center; gap: 6px; white-space: nowrap;">
					${frappe.utils.icon ? frappe.utils.icon('calendar', 'sm') : '🗓️'} <span>${dates}</span>
				</div>
			</div>

			<div class="booking-details text-sm text-muted" style="display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px;">
				${details_html}
			</div>

			<div style="display: flex; justify-content: space-between; align-items: center; margin-top: auto;">
				<div>
					${status_badge}
				</div>
				<a href="/app/resource-booking/${doc.name}" onclick="frappe.set_route('Form', 'Resource Booking', '${doc.name}'); return false;" class="btn btn-default btn-xs">
					${__("View details")}
				</a>
			</div>
		</div>
	`;
}

/**
 * Returns a frappe indicator color based on status.
 * 
 * @param {string} status - The booking status.
 * @returns {string} The color class name.
 */
function get_status_color(status) {
	const s = (status || "").toLowerCase();
	if (["approved", "confirmed", "paid", "completed", "success"].includes(s)) return "green";
	if (["pending", "draft", "unpaid"].includes(s)) return "orange";
	if (["cancelled", "rejected", "failed"].includes(s)) return "red";
	return "blue";
}

/**
 * Renders the detail lines for a booking document.
 * 
 * @param {Object} doc - The booking document.
 * @param {Array<Object>} preview_fields - Fields marked as in_preview to display.
 * @returns {string} The generated HTML string for the details.
 */
function render_booking_details(doc, preview_fields) {
	let details_html = "";
	
	const icon_user = frappe.utils.icon ? frappe.utils.icon('user', 'sm') : '👤';
	const icon_party = frappe.utils.icon ? frappe.utils.icon('building', 'sm') : '🏢';
	const icon_notes = frappe.utils.icon ? frappe.utils.icon('small-message', 'sm') : '📝';
	const icon_default = frappe.utils.icon ? frappe.utils.icon('dot', 'sm') : '•';

	const item_style = "display: flex; align-items: center; gap: 6px; line-height: 1.4;";
	const icon_container = "display: flex; align-items: center; justify-content: center; width: 16px; flex-shrink: 0;";

	if (doc.user) {
		let user_display = doc.user;
		if (frappe.user && frappe.user.full_name(doc.user) && frappe.user.full_name(doc.user) !== doc.user) {
			user_display = `${frappe.user.full_name(doc.user)} <span class="text-muted">(${doc.user})</span>`;
		}
		details_html += `<div style="${item_style}"><span style="${icon_container}">${icon_user}</span> <span>${user_display}</span></div>`;
	}
	if (doc.party_name) details_html += `<div style="${item_style}"><span style="${icon_container}">${icon_party}</span> <span>${doc.party_name}</span></div>`;
	if (doc.notes) details_html += `<div style="${item_style}"><span style="${icon_container}">${icon_notes}</span> <span><strong>${__("Notes")}:</strong> ${doc.notes}</span></div>`;

	const excluded_fields = ["booking_resource", "starts_on", "ends_on", "user", "notes", "status", "party_name"];

	preview_fields.forEach(df => {
		if (!excluded_fields.includes(df.fieldname) && doc[df.fieldname]) {
			details_html += `<div style="${item_style}"><span style="${icon_container}">${icon_default}</span> <span><strong>${__(df.label)}:</strong> ${frappe.format(doc[df.fieldname], df, { inline: true })}</span></div>`;
		}
	});

	return details_html;
}
