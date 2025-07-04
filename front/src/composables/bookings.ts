import { createResource } from "frappe-ui";


export const cancelBooking = createResource({
  url: "erpnext.venue.doctype.item_booking.item_booking.cancel_appointment",
});