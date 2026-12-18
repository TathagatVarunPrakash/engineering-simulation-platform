export function fmt(value: unknown, digits = 4): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return String(value);
    if (Number.isInteger(value) && Math.abs(value) < 1e15) return value.toLocaleString();
    return Number(value.toPrecision(digits)).toLocaleString(undefined, {
      maximumSignificantDigits: digits,
    });
  }
  if (Array.isArray(value)) return value.map((v) => fmt(v, digits)).join(', ');
  return String(value);
}

export function vec(value?: number[] | null, digits = 3): string {
  if (!value || value.length === 0) return '—';
  return value.map((v) => fmt(v, digits)).join(' × ');
}
