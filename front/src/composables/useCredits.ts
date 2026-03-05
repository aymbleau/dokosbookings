import { computed, MaybeRef, unref } from "vue";
import { useCachedResource } from "./resource";

export function useCredits(bookingResource: MaybeRef<string>, uom: MaybeRef<string>) {
	const { res, data } = useCachedResource<number>("bookings.bookings.doctype.booking_credit.booking_credit.get_booking_credits_by_resource", computed(() => ({
		booking_resource: unref(bookingResource),
		uom: unref(uom),
	})))

	data.refresh = () => {
		res.value.reload()
	}
	return data
}
