import { createResource, frappeRequest } from "frappe-ui"
import { computed, ref, watch } from "vue"
import { useSelectedCustomer } from "./useCustomer"
import { useAutoReload } from "./useAutoReload"
import { Resource } from "@/types"

const res = createResource({
  url: "bookings.ui.api.get_cart",
})

// Lines removed by the server because they do not belong to the company of the
// selected venue. The server reports them once: keep them until dismissed.
const droppedItems = ref<string[]>([])
watch(
  () => res.data?.__onload?.dropped_items,
  (items) => {
    if (items?.length) droppedItems.value = [...items]
  },
)

export function useDroppedCartItems() {
  return droppedItems
}

export async function refreshCart() {
  res.update({
    params: {
      customer: useSelectedCustomer().value,
    },
  });
  await res.fetch();
}

export function useCart() {
  if (!res.fetched && !res.loading) {
    refreshCart()
    useAutoReload(res)
  }
  return computed(() => res.data)
}

export function useCartLoading() {
  return computed(() => res.loading)
}

export function useCartResource() {
  return res
}

export function makeUpdateCartRes(): Resource {
  return createResource({
    url: "bookings.ui.api.update_cart",
    onSuccess() {
      refreshCart();
    },
  })
}

export function makePlaceOrderRes(): Resource {
  return createResource({
    url: "bookings.ui.api.place_order",
  })
}
