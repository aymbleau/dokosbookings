// Pure helpers, without imports, so `node --test` can load them (see front/tests).

/** True when both dates fall on the same calendar day, in the local time zone. */
export function isSameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

/** True when a period starts and ends on the given day (today by default). */
export function isPeriodOnDay(start: Date, end: Date, day: Date = new Date()): boolean {
  if (Number.isNaN(+start) || Number.isNaN(+end)) {
    return false;
  }
  return isSameDay(start, day) && isSameDay(end, day);
}
