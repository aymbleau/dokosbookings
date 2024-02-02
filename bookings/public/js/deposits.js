frappe.provide("bookings")

frappe.ui.form.on(cur_frm.doctype, {
	async refresh(frm) {
		if (!this.deposit_selector) {
			this.deposit_selector = new DepositSelector(frm);
		}
	}
})

class DepositSelector {
	constructor(frm) {
		this.frm = frm

		this.grid = this.frm.get_field("taxes").grid;
		this.setup();
	}

	setup() {
		if (!this.grid.deposit_button) {
			const callback = () => {
				this.make_dialog();
				this.dialog.show();
			};
			this.grid.deposit_button = this.grid.add_custom_button(__("Add a deposit"), callback, "top");
		}
	}

	async make_dialog() {
		this.dialog = new frappe.ui.Dialog({
			title: __("Select a deposit type"),
			size: "large",
			fields: [{
				fieldname: "deposit_html",
				fieldtype: "HTML"
			}],
		});

		const deposit_items = await frappe.call({
			method: "bookings.controllers.deposits.get_deposit_types",
			args: {
				doc: this.frm.doc
			}
		})

		const cards = deposit_items.message.map(item => {
			return {
				title: item.item_name,
				subtitle: item.name,
				description: item.description,
				image: item.image,
				image_alt: item.item_name,
				primary_button_label: __("Select"),
				primary_button_action: () => {
					this.frm.add_child("taxes", {
						"charge_type": "Actual",
						"account_head": item.account,
						"description": item.description,
						"tax_amount": item.rate.price_list_rate
					})
					this.dialog.hide()
					this.frm.refresh_fields("taxes")
				}
			}
		})

		new frappe.ui.CardGroup({wrapper: this.dialog.fields_dict.deposit_html.wrapper, cards: cards})

		this.dialog.show();
	}
}