import { createResource } from "frappe-ui";


export const cancelBooking = createResource({
  url: "bookings.bookings.doctype.resource_booking.resource_booking.cancel_appointment",
});