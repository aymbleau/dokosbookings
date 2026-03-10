// Set default calendar view to weekly for Event
// Use Object.assign so eval() returns the full config object (with field_map,
// get_events_method, etc.) — notifications.js:437 relies on eval's return value.
Object.assign(frappe.views.calendar["Event"], {
	options: { initialView: "timeGridWeek" },
});
