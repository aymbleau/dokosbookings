// Copyright (c) 2024, Dokos SAS and contributors
// For license information, please see license.txt

frappe.provide("bookings")

frappe.ui.form.on("Booking Contract", {
	onload(frm) {
		frm.page.clear_actions_menu();
		frm.set_query("print_format", function () {
			return {
				filters: {
					doc_type: frm.doc.doctype,
				},
			};
		});

		frm.set_query("customer_address", erpnext.queries.address_query);
	},

	setup(frm) {
		frappe.dynamic_link = {doc: frm.doc, fieldname: 'customer', doctype: 'Customer'}
		frm.set_query('contact_person', erpnext.queries.contact_query)

		frm.ignore_doctypes_on_cancel_all = ['Booking Deposit', 'Sales Order']
	},

	refresh(frm) {
		frm.page.clear_actions_menu();
		if (frm.doc.docstatus == 1) {
			frm.trigger("setup_buttons_after_validation");
		}

		if (frm.doc.contract_type) {
			frm.trigger("set_one_time_fees");
		}

		frappe.require('bookings.bundle.js', function() {
			frm.trigger("load_resources_editor");
			frm.trigger("load_services_editor");
		})

		frm.trigger("setup_headline");
	},

	customer(frm) {
		erpnext.utils.get_party_details(frm);
	},

	contract_type(frm) {
		if (frm.doc.contract_type) {
			frappe.model.with_doc("Booking Contract Type", frm.doc.contract_type, r => {
				const doc = frappe.get_doc("Booking Contract Type", frm.doc.contract_type)
				frm.events.set_resources(frm, doc);

				frm.meta.fields.forEach(field => {
					if (!(frappe.model.table_fields + frappe.model.layout_fields).includes(field.fieldtype) && Object.keys(doc).includes(field.fieldname)) {
						frm.set_value(field.fieldname, doc[field.fieldname])
					}
				})

				frm.trigger("set_unit_price");
				frm.trigger("set_one_time_fees");
			})
		}
	},

	set_on_time_fees(frm) {
		frappe.db.get_value("Booking Contract Type", frm.doc.contract_type, "one_time_billing_item", r => {
			if (r && r.one_time_billing_item) {
				frm.toggle_display("one_time_fees", true);
			} else {
				frm.toggle_display("one_time_fees", false);
			}
		})
	},

	async set_unit_price(frm) {
		const r = await frappe.xcall("bookings.bookings.doctype.booking_contract.booking_contract.get_contract_pricing", {
			doc: frm.doc,
		});

		if (!r?.exc) {
			frm.set_value("recurring_rate", r.recurring_fee);
			frm.set_value("one_time_fees", r.one_time_fee);
			frm.set_value("deposit", r.deposit);
		}
	},

	load_resources_editor(frm) {
		const has_write_permission = frm.doc.docstatus == 0 && frappe.model.can_write(frm.doctype, frm.doc.name);
		if (!frm.resources_editor) {
			const resources_area = $(frm.fields_dict.resources_html.wrapper);
			frm.resources_editor = new bookings.ResourcesEditor(resources_area, frm, !has_write_permission);
		}
		frm.resources_editor.show(!has_write_permission);
	},

	set_resources(frm, doc) {
		frm.set_value("resources", []);
		doc.resources.forEach((template) => {
			const { booking_resource } = template;
			if (!frm.doc.resources.find((d) => d.booking_resource === booking_resource)) {
				frm.add_child("resources", { booking_resource });
			}
		})

		if (frm.resources_editor) {
			frm.resources_editor.refresh()
		}
	},

	load_services_editor(frm) {
		const has_write_permission = frm.doc.docstatus == 0 && frappe.model.can_write(frm.doctype, frm.doc.name);
		if (!frm.services_editor) {
			const services_area = $(frm.fields_dict.services_html.wrapper);
			frm.services_editor = new bookings.ServicesEditor(services_area, frm, !has_write_permission);
		}
		frm.services_editor.show(!has_write_permission);
	},

	set_services(frm) {
		frm.set_value("services", []);

		if (!frm.doc.resources.length && frm.services_editor) {
			frm.services_editor.refresh();
		} else {
			frm.doc.resources.forEach((template) => {
				frappe.model.with_doc("Booking Resource", template.booking_resource, () => {
					const doc = frappe.get_doc("Booking Resource", template.booking_resource)
					frm.events.add_services(frm, doc.services);
				})
			})
		}
	},

	add_services(frm, services) {
		services.forEach(row => {
			const { service } = row;
			if (!frm.doc.services.find((d) => d.service === service)) {
				frm.add_child("services", { service: service });
			}
		})

		// TODO: Handle refresh after update
		if (frm.services_editor) {
			frm.services_editor.refresh()
		}
	},

	contract_start_date(frm) {
		if (frm.doc.contract_start_date) {
			frappe.db.get_value("Booking Contract Type", frm.doc.contract_type, "contract_duration", r => {
				if (r && r.contract_duration) {
					frm.set_value("contract_end_date", frappe.datetime.add_days(
						frappe.datetime.add_months(frm.doc.contract_start_date, r.contract_duration), -1
					));
				}
			})
		}
	},

	resource_added(frm) {
		frm.trigger("set_services");
	},

	resource_removed(frm) {
		frm.trigger("set_services");
	},

	terminate_contract(frm) {
		frappe.call({
			method: "get_termination_date",
			doc: frm.doc
		}).then(res => {
			frappe.prompt([
				{
					fieldname: 'termination_date',
					label: __('Termination Date'),
					fieldtype: 'Date',
					reqd: 1,
					default: res.message
				}
			],
			function(data) {
				frappe.call({
					method: "terminate_contract",
					doc: frm.doc,
					args: {
						termination_date: data.termination_date
					}
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract terminated"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			}, __('Terminate this contract'), __('Validate'));
		})
	},

	amend_contract(frm) {
		const onload = (doc) => {
			doc.amended_contract = frm.doc.name;
			doc.amendment_start_date = frappe.datetime.now_date()
			doc.signature_datetime = null;
			doc.signatory = null;
			doc.signature = null;
			doc.signature_checkbox = 0;
			doc.contract = "";
			doc.status = "Draft";
			doc.route = null;
		}
		frm.copy_doc(onload, 1);
	},

	setup_buttons_after_validation(frm) {
		if (frm.doc.status == "Pending") {
			frm.page.add_action_item(__('Send to customer'), () => {
				frappe.call({
					method: "send_to_customer",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract sent to customer"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			});
		} else if (frm.doc.status == "Pending Signature") {
			frm.page.add_action_item(__('Resend to customer'), () => {
				frappe.call({
					method: "send_to_customer",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract sent to customer"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			});
		} else if (["Active", "Amended"].includes(frm.doc.status) && !frm.doc.amended_contract) {
			frm.page.add_action_item(__('Amend contract'), () => {
				frm.trigger("amend_contract")
			})

			frm.page.add_action_item(__('Terminate contract'), () => {
				frm.trigger("terminate_contract")
			})
		}

		if (["Pending", "Pending Signature"].includes(frm.doc.status)){
			frm.page.add_action_item(frm.doc.amended_contract ? __('Validate amendment') : __('Validate contract'), () => {
				frappe.call({
					method: "validate_contract",
					doc: frm.doc
				}).then(r => {
					if (!r.exc) {
						frappe.show_alert({
							message: __("Contract validated"),
							indicator: "green"
						})
						frm.reload_doc()
					}
				})
			})
		}
	},

	setup_headline(frm) {
		if (frm.doc.contract_end_date) {
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline_alert(__("This contract is set to be terminated on {0}", [frappe.datetime.str_to_user(frm.doc.contract_end_date)]));
		}
	}
});