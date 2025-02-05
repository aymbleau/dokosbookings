import { Resource } from "@/types"
import { createResource } from "frappe-ui"
import { computed } from "vue"

const res: Resource<Record<string, any>> & { get: any } = createResource({
  url: "bookings.ui.api.get_all_settings",
  cache: "bookings.ui.api.get_all_settings",
})

function maybeReload() {
  if (!res.fetched && !res.loading) {
    res.reload()
  }
}

export function useTheming() {
  maybeReload()
  return computed(() => res.data?.website_theme || {})
}

export function useWebsiteSettings() {
  maybeReload()
  return computed(() => res.data?.website_settings || {})
}

export function usePortalSettings() {
  maybeReload()
  return computed(() => res.data?.bookings_portal_settings || {})
}

// TODO: Reload based on active company?
export function useCartSettings() {
  maybeReload()
  return computed(() => res.data?.cart_settings || {})
}

// const resCartSettings = createResource({
//   url: "bookings.ui.api.get_cart_settings",
// })

// export function useCartSettings() {
//   if (!resCartSettings.get?.fetched && !resCartSettings.loading) {
//     resCartSettings.reload()
//   }
//   return computed(() => resCartSettings.data)
// }
