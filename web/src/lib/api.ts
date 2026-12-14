// Client for coach/gui.py. Writes carry this launch's token from <meta name="cs2c-token">.
import type { Health, Live, State } from './types'

const token = (): string => document.querySelector<HTMLMetaElement>('meta[name="cs2c-token"]')?.content ?? ''

export class ApiError extends Error {
  constructor(public status: number, public code: string, public detail: unknown = null) {
    super(`${status} ${code}`)
  }
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path, { cache: 'no-store' })
  if (!r.ok) throw new ApiError(r.status, 'get')
  return (await r.json()) as T
}

export const getState = (): Promise<State> => get<State>('/api/state')
export const getHealth = (): Promise<Health> => get<Health>('/api/health')
export const getLive = (): Promise<Live | null> => get<Live | null>('/api/live')

export async function post(action: string, body: Record<string, unknown>): Promise<void> {
  const r = await fetch(`/api/${action}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CS2C-Token': token() },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const j = (await r.json().catch(() => ({}))) as { error?: string; detail?: unknown }
    throw new ApiError(r.status, j.error ?? 'post', j.detail ?? null)
  }
  document.dispatchEvent(new CustomEvent('cs2c:changed'))
}
