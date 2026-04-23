frappe.provide("frappe.ui.document_timeline_settings");

const SALES_DOCTYPES = {
	Quotation: "Quotation Item",
	"Sales Order": "Sales Order Item",
	"Sales Invoice": "Sales Invoice Item",
};

for (const [doctype, link_field_doctype] of Object.entries(SALES_DOCTYPES)) {
	frappe.ui.document_timeline_settings[doctype] ??= [];
	frappe.ui.document_timeline_settings[doctype].push({
		doctype: "Resource Booking",
		fields: ["status"],
		timeline_date: "starts_on",
		timeline_title: "booking_resource",
		timeline_image: "booking_resource.image",
		link_field: "resource_booking",
		link_field_doctype,
	});
}
