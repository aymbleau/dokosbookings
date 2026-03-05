import frappe


def execute():
	"""Migrate Product Bundle configurations to Booking Resource linked_resources."""
	if not frappe.db.table_exists("Product Bundle"):
		return

	bundles = frappe.get_all(
		"Product Bundle",
		filters={"disabled": False},
		fields=["name", "new_item_code"],
	)

	# Accumulate all linked resources per parent, then save once per resource
	resource_links: dict[str, list[dict]] = {}

	for bundle in bundles:
		parent_resource = frappe.db.get_value(
			"Booking Resource", {"item": bundle.new_item_code, "disabled": False}
		)
		if not parent_resource:
			continue

		bundle_items = frappe.get_all(
			"Product Bundle Item",
			filters={"parent": bundle.name},
			fields=["item_code", "qty"],
		)

		for bundle_item in bundle_items:
			child_resource = frappe.db.get_value(
				"Booking Resource", {"item": bundle_item.item_code, "disabled": False}
			)
			if not child_resource:
				continue

			if frappe.db.exists(
				"Booking Resource Linked Resource",
				{
					"parent": parent_resource,
					"parenttype": "Booking Resource",
					"booking_resource": child_resource,
				},
			):
				continue

			resource_links.setdefault(parent_resource, []).append({
				"booking_resource": child_resource,
				"qty": int(bundle_item.qty),
			})

	for parent_resource, items in resource_links.items():
		doc = frappe.get_doc("Booking Resource", parent_resource)
		for item in items:
			doc.append("linked_resources", item)
		doc.flags.ignore_validate = True
		doc.save(ignore_permissions=True)
