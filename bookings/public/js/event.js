frappe.ui.form.on("Event", {
  async venue(frm) {
    if (frm.doc?.published_address || !frm.doc?.venue) return;
    const res = await frappe.db.get_value("Booking Venue", frm.doc.venue, "published_address");
    if (frm.doc?.published_address || !frm.doc?.venue) return;
    const addr = res?.message?.published_address;
    if (addr) {
      frm.set_value("published_address", addr);
    }
  },
});
