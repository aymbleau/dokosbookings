import { createResource } from "frappe-ui"
import { computed } from "vue"
import { useAutoReload } from "./useAutoReload"

const res = createResource({
  url: "bookings.ui.api.get_cart_settings",
})

export function useCartSettings() {
  if (!res.get?.fetched && !res.loading) {
    res.reload()
    // useAutoReload(res)
  }
  return computed(() => res.data)
}
