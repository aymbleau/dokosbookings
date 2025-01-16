import { booking_event_t } from "@/types";

export function makeGetGroupForEvent() {
  // Assume events are sorted
  const today = new Date();
  const y = today.getFullYear();
  const m = today.getMonth();
  const d = today.getDate();
  const D = today.getDay();
  const dts = today.toDateString();
  const firstDayOfWeek = 1;
  const startOfWeek = new Date(y, m, d - D + firstDayOfWeek);
  const endOfWeek = new Date(y, m, d + (6 - D) + firstDayOfWeek);
  const startOfMonth = new Date(y, m, 1);
  const endOfMonth = new Date(y, m + 1, 0);

  return (event: booking_event_t) => {
    const dt = new Date(event.starts_on);

    const isToday = dts === dt.toDateString();
    if (isToday) {
      return "today";
    }

    const isThisWeek = dt >= startOfWeek && dt <= endOfWeek;
    if (isThisWeek) {
      return "thisWeek";
    }

    const isThisMonth = dt >= startOfMonth && dt <= endOfMonth;
    if (isThisMonth) {
      return "thisMonth";
    }

    return "future";
  };
}

export function* groupEvents(events: Array<booking_event_t>) {
  if (!events) {
    return;
  }

  const getGroupForEvent = makeGetGroupForEvent();

  let lastGroupKey: ReturnType<typeof getGroupForEvent> | "" = "";
  let lastGroupEvents: Array<booking_event_t> = [];

  function* grp() {
    if (lastGroupKey && lastGroupEvents.length) {
      yield {
        groupKey: lastGroupKey,
        events: lastGroupEvents,
      } as const;
    }
  }

  for (const event of events) {
    const group = getGroupForEvent(event);
    if (group == lastGroupKey) {
      lastGroupEvents.push(event);
    } else {
      yield* grp();
      lastGroupKey = group;
      lastGroupEvents = [];
    }
  }
  if (lastGroupKey) {
    yield* grp();
  }
}

export function getIcsUrl(eventId: string) {
  if (!eventId) {
    return "";
  }

  const url = new URL("/api/method/bookings.ui.api.download_ical", window.location.origin);
  url.searchParams.append("id", eventId);
  // TODO
  // const url = new URL("/api/method/frappe.utils.icalendar.download_ical", window.location.origin);
  // url.searchParams.append("doctype", "Event");
  // url.searchParams.append("name", eventId);
  return url.href;
}
