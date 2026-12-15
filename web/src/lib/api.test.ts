import { beforeEach, describe, expect, it, vi } from 'vitest'
import { json, stubFetch } from '../test/fixtures'
import { ApiError, getHealth, getLive, getState, post } from './api'

const page = (token: string | null) =>
  new Response(`<html><head>${token === null ? '' : `<meta name="cs2c-token" content="${token}">`}</head></html>`, { status: 200 })

const headers = (init?: RequestInit) => init?.headers as Record<string, string>

beforeEach(() => {
  document.head.innerHTML = '<meta name="cs2c-token" content="old">'
})

describe('reads', () => {
  it('GETs state, health and live without caching', async () => {
    const f = stubFetch((url) => json({ url }))
    expect(await getState()).toEqual({ url: '/api/state' })
    expect(await getHealth()).toEqual({ url: '/api/health' })
    expect(await getLive()).toEqual({ url: '/api/live' })
    expect(f).toHaveBeenCalledWith('/api/state', { cache: 'no-store' })
  })

  it('throws ApiError on a non-2xx answer', async () => {
    stubFetch(() => json({}, 500))
    const e = await getState().catch((x: unknown) => x)
    expect(e).toBeInstanceOf(ApiError)
    expect(e).toMatchObject({ status: 500, code: 'get', detail: null, message: '500 get' })
  })
})

describe('post', () => {
  it('sends JSON with the page token and announces the change', async () => {
    const f = stubFetch(() => json({ ok: true }))
    const changed = vi.fn()
    document.addEventListener('cs2c:changed', changed)
    await post('rating', { rating: 9000 })
    document.removeEventListener('cs2c:changed', changed)
    const [url, init] = f.mock.calls[0]
    expect(url).toBe('/api/rating')
    expect(init?.method).toBe('POST')
    expect(headers(init)).toEqual({ 'Content-Type': 'application/json', 'X-CS2C-Token': 'old' })
    expect(init?.body).toBe('{"rating":9000}')
    expect(changed).toHaveBeenCalledOnce()
  })

  it('sends an empty token when the page has none', async () => {
    document.head.innerHTML = ''
    const f = stubFetch(() => json({}, 200))
    await post('abort', {})
    expect(headers(f.mock.calls[0][1])['X-CS2C-Token']).toBe('')
  })

  it('surfaces the server error code and detail', async () => {
    stubFetch(() => json({ error: 'score', detail: { shots: 3 } }, 409))
    await expect(post('finish', {})).rejects.toMatchObject({ status: 409, code: 'score', detail: { shots: 3 } })
  })

  it('falls back to a generic code when the error body is not JSON', async () => {
    stubFetch(() => new Response('boom', { status: 500 }))
    await expect(post('finish', {})).rejects.toMatchObject({ status: 500, code: 'post', detail: null })
  })

  it('re-reads a fresh token after a server restart and retries once', async () => {
    let calls = 0
    const f = stubFetch((url) => {
      if (!url.startsWith('/api/')) return page('new')
      return ++calls === 1 ? json({ error: 'token' }, 403) : json({})
    })
    await post('start', { drill: 'x' })
    expect(f).toHaveBeenCalledTimes(3)
    expect(f.mock.calls[1][0]).toBe(location.pathname)
    expect(headers(f.mock.calls[2][1])['X-CS2C-Token']).toBe('new')
    expect(document.querySelector<HTMLMetaElement>('meta[name="cs2c-token"]')?.content).toBe('new')
  })

  const refused = async (pageAnswer: () => Response | Promise<Response>): Promise<number> => {
    const f = stubFetch((url) => (url.startsWith('/api/') ? json({ error: 'token' }, 403) : pageAnswer()))
    await expect(post('start', {})).rejects.toMatchObject({ status: 403, code: 'token' })
    return f.mock.calls.length
  }

  it('does not retry when the page cannot be re-read', async () => {
    expect(await refused(() => Promise.reject(new Error('offline')))).toBe(2)
    expect(await refused(() => new Response('', { status: 404 }))).toBe(2)
  })

  it('does not retry without a new token', async () => {
    expect(await refused(() => page(null))).toBe(2)
    expect(await refused(() => page('old'))).toBe(2)
    document.head.innerHTML = ''
    expect(await refused(() => page('new'))).toBe(2)
  })
})
