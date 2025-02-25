import { computed, MaybeRef, unref, watch } from "vue";
import { useCachedResource } from "./resource";

export function useCredits(item: MaybeRef<string>, uom: MaybeRef<string>) {
	const { res, data } = useCachedResource<number>("bookings.bookings.doctype.booking_credit.booking_credit.get_booking_credits_by_item", computed(() => ({
		item: unref(item),
		uom: unref(uom),
	})))

	data.refresh = () => {
		res.value.reload()
	}
	return data
}
