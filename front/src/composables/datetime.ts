import { getLocale } from "./getLocale"

export function ymdhms(date: Date | string | null) {
  if (!date) {
    return "";
  } else if (typeof date == "string") {
    return ymdhms(new Date(date));
  }
  return date.toISOString();
}


export function ymd(date: Date | string | null | undefined) {
  if (!date) {
    return "";
  } else if (typeof date == "string") {
    return date.split("T")[0];
  }
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function formatDateShort(date?: Date) {
  return formatDate(date, {
    year: "numeric",
    month: "numeric",
    day: "numeric",
    weekday: undefined,
  })
}

export function formatDateWithYear(value?: string) {
  if (!value) return ""
  // A bare "YYYY-MM-DD" parses as UTC midnight, which is the previous day west of UTC
  const date = new Date(`${value}T00:00`)
  return new Intl.DateTimeFormat(getLocale(), { day: "numeric", month: "short", year: "numeric" }).format(date)
}

export function formatDate(date?: Date, overrides = {}) {
  if (!date) return "";

  const format = {
    year: "numeric",
    month: "short",
    day: "numeric",
    weekday: "short",
    ...overrides,
  }

  const today = overrides?.refDate ?? new Date()
  if (date.getFullYear() === today.getFullYear()) {
    delete format.year

    // if (date.getMonth() == today.getMonth()) {
    // 	if (dateRange.value?.match(/this month/i)) {
    // 		delete format.month
    // 	}
    // }
  }

  try {
    const formatter = new Intl.DateTimeFormat(getLocale(), format)
    return formatter.format(date)
  } catch (error) {
    console.error(error)
    return String(date)
  }
}

export function formatDateTime(date?: Date, refDate?: Date | 'no') {
  if (!date) return "";

  const format = {
    year: "numeric",
    month: "short",
    day: "numeric",
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
  }

  if (refDate == 'no') {
    refDate = new Date()
    refDate.setFullYear(1, 1, 1);
  }

  refDate ??= new Date()
  if (date.getFullYear() === refDate.getFullYear()) {
    delete format.year

    if (date.getMonth() == refDate.getMonth() && date.getDate() == refDate.getDate()) {
      delete format.month
      delete format.day
      delete format.weekday
    }
  }

  try {
    const formatter = new Intl.DateTimeFormat(getLocale(), format)
    return formatter.format(date)
  } catch (error) {
    console.error(error)
    return String(date)
  }
}


export function formatTime(date: Date, refDate?: Date) {
  const format = {
    hour: "2-digit",
    minute: "2-digit",
  }

  if (refDate && ymd(date) != ymd(refDate)) {
    return formatDateTime(date)
  }

  try {
    const formatter = new Intl.DateTimeFormat(getLocale(), format)
    return formatter.format(date)
  } catch (error) {
    console.error(error)
    return String(date)
  }
}

export function formatDateTimeRange(date1?: Date, date2?: Date, _refDate?: Date | "no"): string {
  const refDate = (_refDate == "no") ? null : (_refDate ?? new Date())

  const format = {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "numeric",
  }

  const y1 = date1?.getFullYear()
  const y2 = date2?.getFullYear()
  const y3 = refDate?.getFullYear() ?? '-'

  if (y1 === y2 && y1 === y3) {
    const ymd1 = ymd(date1)
    const ymd2 = ymd(date2)
    const ymd3 = ymd(refDate) || '-'

    delete format.year
    if (ymd1 === ymd2 && ymd1 === ymd3) {
      delete format.month
      delete format.day
    }
  }

  try {
    const formatter = new Intl.DateTimeFormat(getLocale(), format)
    if (date1 && date2) return formatter.formatRange(date1, date2)
    if (date1) return formatter.format(date1)
    if (date2) return "–" + formatter.format(date2)
    return "?"
  } catch (error) {
    console.error(error)
    return `${date1} - ${date2}`
  }
}

export function addDays(date: Date | string, nDays: number) {
  if (!date) {
    return
  }
  if (typeof date == "string") {
    date = new Date(date)
  }
  const d = new Date(date)
  d.setDate(d.getDate() + nDays)
  return d
}

export function midnight(date: Date | string) {
  if (!date) {
    return null;
  }
  const d = new Date(date)
  d.setHours(0, 0, 0)
  return d
}

export function formatRangeInDays(start?: Date, end?: Date, night: boolean = false): string {
  if (!start || !end) {
    return ""
  }
  const nDays = Math.round(((+end) - (+start)) / (24 * 3.6e6))

  if (night) {
    if (nDays >= 2) {
      return __("{0} nights", [nDays])
    } else {
      return __("{0} night", [nDays])
    }
  }

  return new Intl.NumberFormat(getLocale(), {
    style: "unit",
    unit: "day",
    unitDisplay: "long",
  }).format(nDays)
}

const durationUnitLabel = (k: string) => {
  return {
    year: __("year"),
    month: __("month"),
    day: __("d."),
    hour: __("hr."),
    minute: __("min."),
    second: __("sec."),
  }[k]
}
export function formatDuration(milliseconds: number): string {
  let seconds = milliseconds / 1000

  if (seconds === 0) {
    return `0 ${__("sec.")}`;
  }

  const intervals = {
    year: 31536000,
    month: 2592000,
    day: 86400,
    hour: 3600,
    minute: 60,
    second: 1,
  };

  let result = [];

  for (const [key, value] of Object.entries(intervals)) {
    const intervalCount = Math.floor(seconds / value);
    if (intervalCount > 0) {
      result.push(`${intervalCount} ${durationUnitLabel(key)}`);
      seconds -= intervalCount * value;
    }
  }

  return result.join(", ").replace(/,([^,]*)$/, ` ${__("and")}$1`);
}
