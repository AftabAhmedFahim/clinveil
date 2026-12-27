export function formatNumber(value: number): string {
  return value.toLocaleString('en-US')
}

/**
 * Share of a total with two decimals. It never rounds a partial share up to
 * "100.00%" or a non-zero share down to "0.00%".
 */
export function formatPercent(part: number, total: number): string {
  if (total === 0) return '0.00%'
  const text = ((part / total) * 100).toFixed(2)
  if (text === '100.00' && part < total) return '>99.99%'
  if (text === '0.00' && part > 0) return '<0.01%'
  return `${text}%`
}
