import { createResource } from "frappe-ui";


export const cancelBooking = createResource({
  url: "bookings.bookings.doctype.item_booking.item_booking.cancel_appointment",
});