import { createResource } from "frappe-ui"
import { computed } from "vue"

const res = createResource({
  url: "bookings.ui.get_website_theme",
  cache: "bookings.ui.get_website_theme",
})

export function useTheming() {
  if (!res.get?.fetched) {
    res.reload()
  }
  return computed(() => res.data || {})
}


const resWebSettings = createResource({
  url: "bookings.ui.get_website_settings",
  cache: "bookings.ui.get_website_settings",
})

export function useWebsiteSettings() {
  if (!resWebSettings.get?.fetched) {
    resWebSettings.reload()
  }
  return computed(() => resWebSettings.data || {})
}
