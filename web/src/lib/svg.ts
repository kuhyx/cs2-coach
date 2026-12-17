// Inline SVG charts, no library. Colours come from CSS classes (tokens), not from here.
import { dayNumber } from './logic'

const NS = 'http://www.w3.org/2000/svg'

function s<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}, ...kids: (Node | string)[]): SVGElementTagNameMap[K] {
  const el = document.createElementNS(NS, tag)
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v))
  el.append(...kids)
  return el
}

export interface Pt {
  date: string
  y: number
  tip?: string
  /** The dot's class, e.g. ok or bad against a gate. */
  cls?: string
}

export interface Series {
  points: Pt[]
  cls: string
  dots?: boolean
  area?: boolean
  /** Its legend entry. */
  name?: string
}

export interface LineOpts {
  series: Series[]
  target?: number
  /** Shade the side of the target line that counts as a pass. */
  higher?: boolean
  /** The target's legend entry, e.g. "target ≤ 15 %". */
  targetName?: string
  yMin?: number
  yMax?: number
  xFrom?: string
  xTo?: string
  /** x is the points' order, 1..N evenly spaced, each numbered and dated, not the calendar:
   *  three matches of one day stood in one vertical line (kuhy, 2026-12-17). */
  seq?: boolean
  /** Axis titles: what is measured (and in what), what runs along. */
  yTitle?: string
  xTitle?: string
  /** Vertical marker, e.g. today. */
  mark?: string
  width?: number
  height?: number
  label: string
}

function niceStep(span: number, ticks: number): number {
  const raw = span / ticks
  const mag = 10 ** Math.floor(Math.log10(raw))
  return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((m) => m >= raw) ?? raw
}

/** A target's legend entry: "target ≥ 80" or "target ≤ 15 %". */
export function targetText(t: { target: number; higher: boolean } | undefined, unit = ''): string | undefined {
  return t && `target ${t.higher ? '≥' : '≤'} ${t.target}${unit}`
}

/** MM.DD, as the match table shows a date. */
const md = (iso: string) => `${iso.slice(5, 7)}.${iso.slice(8, 10)}`

/** The key across the top right, read left to right: each line's name, the target, the zone
 *  (about 7 px a character). */
function legend(o: LineOpts, W: number): SVGGElement {
  const items: [string, SVGElement][] = []
  const swatch = (cls: string) => s('line', { class: cls, x1: 0, x2: 18, y1: 0, y2: 0 })
  for (const ser of o.series) if (ser.name) items.push([ser.name, s('g', { class: `series ${ser.cls}` }, swatch('line'))])
  if (o.targetName && o.target !== undefined) items.push([o.targetName, swatch('target')])
  if (o.target !== undefined && o.higher !== undefined) items.push(['on target', s('rect', { class: 'pass-zone', x: 0, y: -6, width: 18, height: 12 })])
  const width = ([name]: [string, SVGElement]) => name.length * 7 + 30
  let x = W - 12 - items.reduce((n, it) => n + width(it), 0)
  const g = s('g', { class: 'chart-key' })
  for (const it of items) {
    g.append(s('g', { transform: `translate(${x},10)` }, it[1], s('text', { x: 24, y: 4 }, it[0])))
    x += width(it)
  }
  return g
}

export function lineChart(o: LineOpts): SVGSVGElement {
  const W = o.width ?? 640
  const H = o.height ?? 240
  const keyed = o.series.some((x) => x.name) || !!o.targetName
  const P = { l: o.yTitle ? 64 : 48, r: 12, t: keyed ? 30 : 12, b: (o.seq ? 38 : 24) + (o.xTitle ? 18 : 0) }
  const all = o.series.flatMap((x) => x.points)
  const n = Math.max(0, ...o.series.map((x) => x.points.length))
  const at = (p: Pt, i: number) => (o.seq ? i : dayNumber(p.date))
  const xs = o.seq ? [-0.4, Math.max(n - 0.6, 0.6)]
    : all.map((p) => dayNumber(p.date)).concat(o.xFrom ? [dayNumber(o.xFrom)] : [], o.xTo ? [dayNumber(o.xTo)] : [])
  const ys = all.map((p) => p.y).concat(o.target !== undefined ? [o.target] : [])
  let x0 = Math.min(...xs)
  let x1 = Math.max(...xs)
  if (!Number.isFinite(x0)) x0 = x1 = 0
  if (x1 === x0) x1 = x0 + 1
  let y0 = o.yMin ?? Math.min(...ys)
  let y1 = o.yMax ?? Math.max(...ys)
  if (!Number.isFinite(y0)) [y0, y1] = [0, 1]
  if (y1 === y0) [y0, y1] = [y0 - 1, y1 + 1]
  const step = niceStep(y1 - y0, 4)
  y0 = o.yMin ?? Math.floor(y0 / step) * step
  y1 = o.yMax ?? Math.ceil(y1 / step) * step
  const X = (d: number) => P.l + ((d - x0) / (x1 - x0)) * (W - P.l - P.r)
  const Y = (v: number) => H - P.b - ((v - y0) / (y1 - y0)) * (H - P.t - P.b)
  const base = H - P.b

  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': o.label, preserveAspectRatio: 'none' })
  const grid = s('g', { class: 'grid' })
  for (let v = y0; v <= y1 + 1e-9; v += step) {
    grid.append(s('line', { x1: P.l, x2: W - P.r, y1: Y(v), y2: Y(v) }))
    grid.append(s('text', { x: P.l - 6, y: Y(v) + 4, 'text-anchor': 'end' }, String(Math.round(v * 100) / 100)))
  }
  if (o.seq) {
    const first = o.series.find((x) => x.points.length === n)?.points ?? []
    const every = Math.ceil(n / 16)
    first.forEach((p, i) => {
      if (i % every && i !== n - 1) return
      grid.append(s('text', { x: X(i), y: base + 15, 'text-anchor': 'middle' }, String(i + 1)))
      grid.append(s('text', { x: X(i), y: base + 30, 'text-anchor': 'middle', class: 'sub' }, md(p.date)))
    })
  } else {
    for (let d = x0; d <= x1; d++) {
      const iso = new Date(d * 86_400_000).toISOString()
      if (iso.slice(8, 10) === '01' || (d === x0 && x1 - x0 < 40)) {
        grid.append(s('text', { x: X(d), y: base + 18, 'text-anchor': 'middle' }, iso.slice(5, 7) === '01' ? iso.slice(0, 4) : iso.slice(5, 7)))
      }
    }
  }
  svg.append(grid)
  if (o.yTitle) {
    const cy = (P.t + base) / 2
    svg.append(s('text', { class: 'axis-title', x: 14, y: cy, 'text-anchor': 'middle', transform: `rotate(-90 14 ${cy})` }, o.yTitle))
  }
  if (o.xTitle) svg.append(s('text', { class: 'axis-title', x: (P.l + W - P.r) / 2, y: H - 4, 'text-anchor': 'middle' }, o.xTitle))
  if (keyed) svg.append(legend(o, W))

  if (o.target !== undefined) {
    const ty = Y(o.target)
    if (o.higher !== undefined) {
      const [top, bottom] = o.higher ? [P.t, ty] : [ty, base]
      svg.append(s('rect', { class: 'pass-zone', x: P.l, y: top, width: W - P.l - P.r, height: Math.max(0, bottom - top) }))
    }
    svg.append(s('line', { class: 'target', x1: P.l, x2: W - P.r, y1: ty, y2: ty }))
  }
  if (o.mark) {
    const mx = X(dayNumber(o.mark))
    if (mx >= P.l && mx <= W - P.r) svg.append(s('line', { class: 'mark', x1: mx, x2: mx, y1: P.t, y2: base }))
  }
  for (const ser of o.series) {
    const pts = ser.points.map((p, i) => [X(at(p, i)), Y(p.y)] as const)
    if (!pts.length) continue
    const d = pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join('')
    const g = s('g', { class: `series ${ser.cls}` })
    if (ser.area && pts.length > 1) g.append(s('path', { class: 'area', d: `${d}L${pts[pts.length - 1][0]},${base}L${pts[0][0]},${base}Z` }))
    g.append(s('path', { class: 'line', d }))
    if (ser.dots !== false)
      ser.points.forEach((p, i) => g.append(s('circle', { cx: pts[i][0], cy: pts[i][1], r: 3.5, ...(p.cls ? { class: p.cls } : {}) }, s('title', {}, p.tip ?? `${p.date}: ${p.y}`))))
    svg.append(g)
  }
  return svg
}

/** Progress ring, 0..1, with a centre value. */
export function ring(share: number, centre: string, label: string, cls = ''): SVGSVGElement {
  const R = 42
  const C = 2 * Math.PI * R
  const v = Math.max(0, Math.min(1, share))
  return s('svg', { viewBox: '0 0 100 100', class: `ring ${cls}`.trim(), role: 'img', 'aria-label': label },
    s('circle', { class: 'ring-bg', cx: 50, cy: 50, r: R }),
    s('circle', { class: 'ring-fg', cx: 50, cy: 50, r: R, 'stroke-dasharray': `${(v * C).toFixed(1)} ${C.toFixed(1)}`, transform: 'rotate(-90 50 50)' }),
    s('text', { x: 50, y: 50, 'text-anchor': 'middle', 'dominant-baseline': 'central', class: 'ring-text' }, centre))
}

/** Horizontal stacked bar of shares that add up to ~100. */
export function stack(parts: { v: number; cls: string; tip: string }[], label: string): SVGSVGElement {
  const total = parts.reduce((a, p) => a + p.v, 0) || 1
  const svg = s('svg', { viewBox: '0 0 100 8', class: 'stack', role: 'img', 'aria-label': label, preserveAspectRatio: 'none' })
  let x = 0
  for (const p of parts) {
    const w = (p.v / total) * 100
    svg.append(s('rect', { x, y: 0, width: w, height: 8, class: p.cls }, s('title', {}, p.tip)))
    x += w
  }
  return svg
}
