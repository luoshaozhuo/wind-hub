import { getResponse } from 'msw'
import { handlers } from './handlers'

export async function respond(request: Request) {
  request.signal.throwIfAborted()
  const response = await getResponse(handlers, request)
  request.signal.throwIfAborted()
  return response ?? new Response('Unknown preview API', { status: 404 })
}
