frappe.provide("bookings");

bookings.ResourcesEditor = class {
	constructor(wrapper, frm, disable) {
		this.frm = frm;
		this.wrapper = wrapper;
		this.disable = disable;
		this.make_control(wrapper);
	}

	get_options() {
		const checked_options = this.frm.doc.resources?.map((a) => a.booking_resource) ?? [];
		return frappe.db.get_list("Booking Resource", { filters: {"disabled": 0}, limit: 9999 }).then((resources) => {
			return resources.map((resource) => {
				return {
					label: __(resource.name),
					value: resource.name,
					checked: checked_options.includes(resource.name),
				};
			});
		});
	}

	async make_control(wrapper) {
		this.multicheck = frappe.ui.form.make_control({
			parent: wrapper,
			df: {
				fieldname: "resources_multicheck",
				fieldtype: "MultiCheck",
				select_all: true,
				columns: "15rem",
				sort_options: true,
				get_data: () => this.get_options(),
				on_change: () => this.set_resources_in_table(),
			},
			render_input: true,
		});

		let original_func = this.multicheck.make_checkboxes;
		this.multicheck.make_checkboxes = () => {
			original_func.call(this.multicheck);
			this.multicheck.$wrapper.on("click", ".checkbox .label-area", (e) => {
				const name = $(e.target).data("unit");
				if (name) {
					frappe.set_route("Form", "Booking Resource", name);
				}
				e.preventDefault();
			});
			this.set_enable_disable();
		};

		const $create_resource_btn = $(`<button class="btn btn-xs btn-default">`);
		$create_resource_btn.text(__("Create {0}", [__("Resource")]));
		$create_resource_btn.append(" " + frappe.utils.icon("es-line-add", "xs"));
		$create_resource_btn.on("click", async () => {
			await frappe.new_doc("Booking Resource");
		});
		this.multicheck.$select_buttons.append($create_resource_btn);
	}

	set_enable_disable() {
		$(this.wrapper)
			.find('input[type="checkbox"]')
			.attr("disabled", this.disable ? true : false);
	}

	show(disable) {
		this.disable = disable;
		this.refresh();
		this.set_enable_disable();
	}

	refresh() {
		let resource_resources = (this.frm.doc.resources || []).map((a) => a.booking_resource);
		this.multicheck.selected_options = resource_resources;
		this.multicheck.refresh_input();
	}

	set_resources_in_table() {
		this.frm.doc.resources = this.frm.doc.resources ?? [];
		let resources_documents = this.frm.doc.resources;
		let checked_options = this.multicheck.get_checked_options();

		resources_documents.map((resource_doc) => {
			if (!checked_options.includes(resource_doc.booking_resource)) {
				frappe.model.clear_doc(resource_doc.doctype, resource_doc.name);
				this.frm.trigger("resource_removed")
			}
		});

		checked_options.map((resource) => {
			if (!resources_documents.find((d) => d.booking_resource === resource)) {
				this.frm.add_child("resources", { booking_resource: resource });
				this.frm.trigger("resource_added")
			}
		});

		this.frm.dirty();
	}
};