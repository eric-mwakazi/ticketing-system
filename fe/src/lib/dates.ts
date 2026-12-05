/**
 * The backend stores times in UTC but its JSON can leave off the "Z", which
 * would make the browser read them as local time. Treat them as UTC.
 */
export function parseServerDate(value: string): Date {
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
  return new Date(hasZone ? value : `${value}Z`);
}

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
    parseServerDate(value),
  );
}
