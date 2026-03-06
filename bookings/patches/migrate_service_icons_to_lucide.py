import frappe

ICON_MAP = {
	"Arrow Circle": "refresh-cw",
	"Check": "check",
	"Clock": "clock",
	"Credit Card Plus": "credit-card",
	"Desk": "monitor",
	"Link": "link",
	"Mail": "mail",
	"Meeting": "users",
	"Monitor": "monitor",
	"Mug": "coffee",
	"Phone": "phone",
	"Phone Call": "phone-call",
	"Pin": "map-pin",
	"Printer": "printer",
	"Surface Area": "maximize",
	"Tram": "train-front",
	"User": "user",
	"Wheelchair": "accessibility",
	"Wi-Fi": "wifi",
}


def execute():
	for old_name, new_name in ICON_MAP.items():
		frappe.db.set_value(
			"Booking Service",
			{"icon": old_name},
			"icon",
			new_name,
			update_modified=False,
		)
