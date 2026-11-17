import { Resource } from "@/types"
import { createResource } from "frappe-ui"
import { computed } from "vue"

const res: Resource<Record<string, any>> & { get: any } = createResource({
  url: "bookings.ui.api.get_all_settings",
  cache: "bookings.ui.api.get_all_settings",
})

function maybeReload() {
  if (!res.fetched && !res.loading && !res.error) {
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

// Resolves once the settings are loaded (used by the router guard).
export async function ensureSettings() {
  if (!res.fetched && !res.loading) {
    await res.reload()
  } else if (res.loading) {
    await res.promise
  }
  return res.data
}

export type Venue = {
  name: string
  label: string
  company: string
  company_label?: string
  description?: string
  image?: string
  address?: string
}

export type MulticompanyContext = {
  enabled: boolean
  venues?: Venue[]
  current_venue?: Venue | null
}

// Multi-company mode: the visitor chooses a venue, whose company invoices.
export function useMulticompany() {
  maybeReload()
  return computed<MulticompanyContext>(
    () => res.data?.bookings_portal_settings?.multicompany || { enabled: false },
  )
}

export function needsVenue(data = res.data) {
  const mc = data?.bookings_portal_settings?.multicompany
  return Boolean(mc?.enabled && !mc?.current_venue)
}

// The cart settings follow the company of the selected venue: selecting a venue
// reloads the page, so these settings are always the ones of the current company.
export function useCartSettings() {
  maybeReload()
  return computed(() => res.data?.cart_settings || {})
}

// First day of the week as an index (0 = Sunday … 6 = Saturday), matching the
// date picker's `week-start` convention. Falls back to Monday.
export function useFirstDayOfWeek() {
  maybeReload()
  return computed(() => res.data?.booking_settings?.first_day_of_week ?? 1)
}

// Opt-in (Booking Settings): Week UOMs book one fixed calendar week, like
// months. When off, they keep the free date-range picker.
export function useFixedCalendarWeeks() {
  maybeReload()
  return computed(() => Boolean(res.data?.booking_settings?.fixed_calendar_weeks))
}

// Booking Settings' portal_booking_confirmation_mode: only "On Order" confirms the
// bookings when the customer checks out. "On Payment" and "Never" leave them in the
// "Not confirmed" status, so checkout may promise no more than a recorded booking.
export function useBookingsConfirmedOnOrder() {
  maybeReload()
  return computed(
    () => res.data?.booking_settings?.portal_booking_confirmation_mode === "On Order",
  )
}

export function useCouponCodeEnabled() {
  maybeReload()
  return computed(() => Boolean(res.data?.booking_settings?.cart_show_coupon_code))
}

export function hasFeature(key: string) {
  maybeReload()
  return Boolean(res.data?.enabled_features?.[key] || false)
}
