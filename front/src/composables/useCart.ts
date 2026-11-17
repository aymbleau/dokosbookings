import { useMediaQuery } from "@vueuse/core"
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

// Checkout happens next to whatever page the customer is on, so its presentation
// state lives here rather than in the topbar that happens to host the trigger.
//
// The rail needs room the page does not have on a laptop-narrow window, so below
// this width the same panel is shown as a drawer over the page.
const railVisible = useMediaQuery("(min-width: 1024px)")

// Whether the checkout is on screen, in either presentation.
const cartOpen = ref(false)

export function useCartRailVisible() {
  return railVisible
}

export function useCartOpen() {
  return cartOpen
}

export function openCart() {
  cartOpen.value = true
}

export function closeCart() {
  cartOpen.value = false
}

export function toggleCart() {
  cartOpen.value = !cartOpen.value
}

// A new line means the customer just booked something, so the rail shows itself —
// on a first load with a cart too. The drawer is a modal over the page, so it waits
// to be asked for.
watch(
  () => res.data?.total_qty ?? 0,
  (qty, previousQty) => {
    if (railVisible.value && qty > previousQty) openCart()
  },
)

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

export function makeApplyCouponRes(): Resource {
  return createResource({
    url: "bookings.ui.api.apply_coupon_code",
    onSuccess() {
      refreshCart();
    },
    // BCheckoutVoucher shows the message under the field. Any handler here keeps
    // frappe-ui's fallbackErrorHandler from toasting it a second time.
    onError() {},
  })
}

export function makeRemoveCouponRes(): Resource {
  return createResource({
    url: "bookings.ui.api.remove_coupon_code",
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
