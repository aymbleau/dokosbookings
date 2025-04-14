// Copyright (c) 2025, Dokos SAS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Item Booking", {
  refresh(frm) {
    if (frm.doc.neop_access_code) {
      setTimeout(() => {
        frm.set_intro(
          __("{0}: {1}", [
            __("Neop Access Code"),
            frm.doc.neop_access_code,
          ]),
        )
      }, 1000);
    }
  },
});
