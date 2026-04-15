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
	const title = __("{0} ({1})", [doc.booking_resource, doc.name]);
	const dates = `${frappe.datetime.obj_to_user(doc.starts_on)} - ${frappe.datetime.obj_to_user(doc.ends_on)}`;
	
	const details_html = render_booking_details(doc, preview_fields);

	return `
		<div class="booking-card" style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 10px; margin-bottom: 10px;">
			<div class="flex justify-between" style="margin-bottom: 5px;">
				<h5 style="margin: 0;"><a href="/app/resource-booking/${doc.name}" onclick="frappe.set_route('Form', 'Resource Booking', '${doc.name}'); return false;">${title}</a></h5>
				<span class="text-muted text-sm">${dates}</span>
			</div>
			<div class="booking-details text-sm text-muted">
				${details_html}
			</div>
		</div>
	`;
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

	if (doc.user) details_html += `<div><strong>${__("User")}:</strong> ${doc.user}</div>`;
	if (doc.party_name) details_html += `<div><strong>${__("Party")}:</strong> ${doc.party_name}</div>`;
	if (doc.status) details_html += `<div><strong>${__("Status")}:</strong> ${doc.status}</div>`;
	if (doc.notes) details_html += `<div><strong>${__("Notes")}:</strong> ${doc.notes}</div>`;

	const excluded_fields = ["booking_resource", "starts_on", "ends_on", "user", "notes", "status", "party_name"];

	preview_fields.forEach(df => {
		if (!excluded_fields.includes(df.fieldname) && doc[df.fieldname]) {
			details_html += `<div><strong>${__(df.label)}:</strong> ${frappe.format(doc[df.fieldname], df, { inline: true })}</div>`;
		}
	});

	return details_html;
}
