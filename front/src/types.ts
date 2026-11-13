export interface website_item_t {
  web_item_name: string | null
  name: string
  item_name: string | null
  item_code: string
  website_image: string | null
  variant_of: string | null
  has_variants: 0 | 1
  item_group: string
  web_long_description: string | null
  short_description: string | null
  route: string
  website_warehouse: string | null
  ranking: number
  on_backorder: 0 | 1
  no_add_to_cart: 0 | 1
  is_recurring_item: 0 | 1
  in_stock: 0 | 1
  in_cart: 0 | 1
  wished: 0 | 1
  formatted_resource_price?: string
  formatted_number_of_seats?: string
  required_badges?: { name: string }[]
}
// Fields searched by the resource search bar.
export const RESOURCE_SEARCH_FIELDS: (keyof website_item_t)[] = [
  "web_item_name",
  "item_name",
  "name",
  "item_group",
];
export interface badge_grant_routes_t {
  badge_type: string
  lms_course?: { name: string; title: string; url: string } | null
  upcoming_events?: { name: string; subject: string; starts_on: string; route: string }[]
}
export interface required_badge_t {
  name: string
  grant_routes?: badge_grant_routes_t
}
export interface booking_resource_t {
  name: string
  label: string
  item_code: string
  item_group: string
  can_write: boolean
  route: string
  website_item: string
  html_description: string
  services: any[]
  schedule: resource_schedule_t[]
  badges: required_badge_t[]
  prices: booking_resource_price_t[]
  contracts: booking_resource_contract_t[]
  website_item_data: {
    name: string
    route: string
    website_image: string
    web_item_name: string
    description: string
    web_long_description: string
  }
  venue?: {
    id: string;
    name: string;
    label: string;
  }
  custom_fields: {
    fieldname: string;
    label: string;
    reqd: boolean;
    options: string;
    fieldtype: "Data" | "Int" | "Float" | "Currency" | "Text" | "Text Editor" | "Long Text" | "Small Text" | "Check" | "Select";
  }[]
  calendar_display: "Show calendar" | "Only show calendar to logged in users" | "Do not show calendar"
  _perms?: permissions_t;
}
// Opening hours shared by the prices listed in `uoms`.
export interface resource_schedule_t {
  uoms: string[]
  target_type: booking_resource_price_t["target_type"]
  rows: {
    days: string
    ranges: string[]
  }[]
}
export interface booking_resource_slot_t {
  start: string
  end: string
  id: string
  status: "available" | "selected" | "confirmed"
  remaining: number
  number: number
  total_available: number
}
export interface book_resource_param_t {
  start: string | Date
  end: string | Date
  web_item: string
  uom: string
  quantity: number
  skip_cart: boolean
  with_credits: boolean
}
export interface booking_resource_price_t {
  from_uom: string
  from_uom_label?: string
  to_uom: string
  target_type: "Minute" | "Day" | "Week" | "Month" | "Year"
  // Weekday indices (0 = Sunday … 6 = Saturday) bookable under this price's availability.
  available_weekdays?: number[]
  conversion_factor: number
  selector: "short" | "long" | null
  formatted_rate: string | null
  price_doc: {
    rate: number
    uom: string
    calendar: null,
    hide_price: boolean
  }
}
export interface booking_resource_contract_t {
  label: string
  website_item_route: string
  contract_type: string
  billing_recurrence: string
  recurring_billing_item: string
}
export interface item_booking_t {
  id: string;
  route: string;
  label: string;
  booking_resource: string;
  status: string;
  starts_on: string;
  ends_on: string;
  image: string;
  group: string;
  item_group: string;
}
export interface booking_event_t {
  id: string;
  subject: string;
  description: string;
  starts_on: string;
  status: "Confirmed" | "Not Confirmed" | "Open" | "Closed" | "Completed" | "Cancelled";
  ends_on: string;
  image: string;
  allow_registrations: string;
  allow_cancellations: string;
  published_address_geolocation?: {
    lon: number;
    lat: number;
  };
  venue?: {
    id: string;
    name: string;
    label: string;
  };
  category?: {
    id: string;
    name: string;
    label: string;
  };
  registration_item?: {
    item_code: string;
    rate: number;
    currency: string;
  };
  grants_badge?: {
    name: string;
  };
  registrations?: event_registration_t[];
  capacity_info?: event_capacity_info_t;
  category_label?: string;
  venue_label?: string;
  liked_by_me: boolean;
  registered_by_me: boolean;
  attachments?: event_attachment_t[];
}
export interface event_attachment_t {
  name: string;
  file_name: string;
  file_url: string;
}
export interface event_capacity_info_t {
  allow_registrations: boolean;
  current: number;
  free: number | "Infinity";
  overbooking: number;
  is_full: boolean;
  has_limit: boolean;
  limit: number | "Infinity";
  registration_closed: boolean;
}
export interface event_registration_t {
  name: string;
  docstatus: 0 | 1 | 2;
  first_name: string;
  last_name: string;
  payment_status: string;
  amount?: number;
  event: string;
  creation: string;
  event_subject: string;
  event_starts_on: string;
  event_ends_on: string | null;
}
export interface credit_conversion_t {
  booking_resource: string
  uom: string
  credits: string
}
export interface credit_type_t {
  id: string
  conversion_table: credit_conversion_t[]
  credits: number
  image: string
  item: string
  label: string
  uom: string
  validity: number | null
  website_item: string
  route: string
  formatted_price: string
}
export interface payment_method_t {
  id: string
  payment_method: string
}

export interface Resource<A = unknown> {
  auto: boolean;
  loading: boolean;
  error: string & { exc_type: string; exc: string; response: {}; messages: string[] };
  fetched: boolean;
  data: A;
  pageLength: number;
  totalCount: number;
  hasNextPage: boolean;
  list: {
    loading: boolean;
  };
  next: () => void;
  reload: () => void;
  update: (r: unknown) => void;
  fetch(r: unknown): Promise<unknown>;
}

export interface permissions_t {
  write: boolean;
}


export interface file_t {
  name: string;
  file_url: string
}