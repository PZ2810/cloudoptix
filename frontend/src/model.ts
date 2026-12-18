export type Group = { name: string; currency: string; amount: string }
export type Period = { start: string; end: string; estimated: boolean; groups: Group[]; totals: Record<string, string> }
export type Cost = { start: string; end: string; metric: string; complete: boolean; periods: Period[] }
export type Finding = { kind: string; region: string; resource: string; state: string; evidence: string; observed: string; review: string; savings: string }

export function money(amount: string, currency: string): string {
  const n = Number(amount)
  if (!Number.isFinite(n)) return 'Unavailable'
  try { return new Intl.NumberFormat('en', { style: 'currency', currency }).format(n) }
  catch { return amount + ' ' + currency }
}

export function summary(cost: Cost) {
  return cost.periods.flatMap(p => Object.entries(p.totals).map(([currency, amount]) => ({
    label: p.start.slice(0, 7), currency, amount, estimated: p.estimated
  })))
}

