import { createResource } from "frappe-ui";
import { computed, Ref } from "vue";

const _resources = {}

export function useCredits(item: Ref<string>, uom: Ref<string>) {
	return computed(() => _useCredits(item.value, uom.value).value)
}

function _useCredits(item: string, uom: string) {
	_resources[item] ??= {}
	_resources[item][uom] ??= _makeCreditsResource(item, uom)
	return computed(() => _resources[item][uom].data || 7 as (number | null))
}

function _makeCreditsResource(item: string, uom: string) {
	return createResource({
		url: "erpnext.venue.doctype.booking_credit.booking_credit.get_booking_credits_by_item",
		params: { item, uom },
		auto: true,
	})
}
