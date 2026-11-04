frappe.ui.form.on("Subscription", {
	refresh(frm) {
		if (frm.is_new()) return;

		frappe.require("bookings.bundle.js", function () {
			if (!frm.booking_credit_allocation_rules) {
				frm.booking_credit_allocation_rules = new bookings.BookingCreditAllocationRuleTable({
					frm: frm,
					link_field: "subscription",
					start_date_field: "start",
				});
			}
			frm.booking_credit_allocation_rules.refresh();
		});
	},

	// A booking contract and its subscription end together: stopping or resuming the subscription
	// terminates the contract or cancels its termination, the server refusing any other change
	cancel_this_subscription(frm) {
		frm.events.act_through_booking_contract(frm, "cancel_this_subscription", (contract) =>
			frm.events.terminate_booking_contract(frm, contract)
		);
	},

	abort_cancel_this_subscription(frm) {
		frm.events.act_through_booking_contract(frm, "abort_cancel_this_subscription", (contract) =>
			frm.events.cancel_booking_contract_termination(frm, contract)
		);
	},

	async act_through_booking_contract(frm, subscription_action, contract_action) {
		const contract = frm.doc.booking_contract
			? (
					await frappe.db.get_value("Booking Contract", frm.doc.booking_contract, [
						"name",
						"docstatus",
						"termination_requested",
						"contract_end_date",
					])
			  ).message
			: null;

		if (contract?.docstatus !== 1) {
			const [erpnext_action] = frappe.ui.form.get_event_handler_list("Subscription", subscription_action);
			return erpnext_action(frm);
		}

		contract_action(contract);
	},

	async terminate_booking_contract(frm, contract) {
		const { message: default_termination_date } = await frappe.call({
			method: "run_doc_method",
			args: { dt: "Booking Contract", dn: contract.name, method: "get_termination_date" },
		});

		frappe.prompt(
			{
				fieldname: "termination_date",
				label: __("Termination Date"),
				fieldtype: "Date",
				reqd: 1,
				default: default_termination_date,
				description: __(
					"This subscription is billed under booking contract {0}, which will be terminated on the same date.",
					[contract.name]
				),
			},
			({ termination_date }) =>
				frm.events.run_booking_contract_method(
					frm,
					contract,
					"terminate_contract",
					{ termination_date },
					__("Contract terminated")
				),
			__("Terminate booking contract {0}", [contract.name]),
			__("Terminate")
		);
	},

	cancel_booking_contract_termination(frm, contract) {
		if (!contract.termination_requested) {
			frappe.msgprint(
				__("This subscription ends with booking contract {0}. Amend the contract to change its end date.", [
					contract.name,
				])
			);
			return;
		}

		frappe.confirm(
			__(
				"Resuming this subscription cancels the termination of booking contract {0}, scheduled on {1}. The contract will resume its original term.",
				[contract.name, frappe.datetime.str_to_user(contract.contract_end_date)]
			),
			() =>
				frm.events.run_booking_contract_method(
					frm,
					contract,
					"cancel_termination",
					{},
					__("Termination cancelled")
				)
		);
	},

	run_booking_contract_method(frm, contract, method, args, success_message) {
		frappe
			.call({
				method: "run_doc_method",
				args: { dt: "Booking Contract", dn: contract.name, method, args },
			})
			.then((r) => {
				if (!r.exc) {
					frappe.show_alert({ message: success_message, indicator: "green" });
					frm.reload_doc();
				}
			});
	},
});

// A plan line books one place on its booking resource per unit of quantity
frappe.ui.form.on("Subscription Plan Detail", {
	qty(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "booked_places", row.booking_resource ? Math.max(cint(row.qty), 1) : 0);
	},
	booking_resource(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "booked_places", row.booking_resource ? Math.max(cint(row.qty), 1) : 0);
	},
});
