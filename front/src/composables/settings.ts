import { Resource } from "@/types"
import { createResource } from "frappe-ui"
import { computed } from "vue"

const res: Resource<Record<string, any>> & { get: any } = createResource({
  url: "bookings.ui.api.get_all_settings",
  cache: "bookings.ui.api.get_all_settings",
})

export function useTheming() {
  if (!res.get?.fetched && !res.loading) {
    res.reload()
  }
  return computed(() => res.data?.website_theme || {})
}

export function useWebsiteSettings() {
  if (!res.get?.fetched && !res.loading) {
    res.reload()
  }
  return computed(() => res.data?.website_settings || {})
}

export function usePortalSettings() {
  if (!res.get?.fetched && !res.loading) {
    res.reload()
  }
  return computed(() => res.data?.bookings_portal_settings || {})
}

// TODO: Reload based on active company?
export function useCartSettings() {
  if (!res.get?.fetched && !res.loading) {
    res.reload()
  }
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
