// Copyright (c) 2025, Dokos SAS and Contributors
// See license.txt

frappe.provide("bookings.ui");

bookings.ui.BookingHeatmap = class BookingHeatmap {
	constructor(opts) {
		Object.assign(this, opts);
		this.months_back = opts.months_back || 6;
		this.show();
	}

	show() {
		this.wrapper.innerHTML = `<div class="booking-heatmap-loading">${__("Loading")}...</div>`;
		this.fetch_data().then((data) => {
			this.data = data;
			this.render();
		});
	}

	fetch_data() {
		const end = frappe.datetime.get_today();
		const start = frappe.datetime.add_days(end, -(7 * 4 * this.months_back));

		return frappe
			.xcall(
				"bookings.bookings.api.widgets.get_booking_heatmap_data",
				{ start, end }
			)
			.then((r) => r || {});
	}

	render() {
		this.wrapper.innerHTML = "";

		const container = document.createElement("div");
		container.className = "booking-heatmap";

		const header = document.createElement("div");
		header.className = "heatmap-header";
		header.innerHTML = `<span class="heatmap-title">${__("Booking Activity")}</span>`;
		container.appendChild(header);

		const chart_wrapper = document.createElement("div");
		chart_wrapper.id = "booking-heatmap-chart-" + frappe.utils.get_random(5);
		container.appendChild(chart_wrapper);

		this.wrapper.appendChild(container);

		const start = new Date(
			moment().subtract(this.months_back, "months").toDate()
		);

		this.chart = new frappe.Chart(chart_wrapper, {
			type: "heatmap",
			start,
			countLabel: __("bookings"),
			discreteDomains: 1,
			radius: 3,
			data: {
				dataPoints: this.data,
			},
		});
	}
};
