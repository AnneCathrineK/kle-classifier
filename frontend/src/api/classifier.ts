import type { SuggestResponse, Suggestion } from '../types/kle'

/** Ask the backend for the k best KLE emner for a text. Throws Error with a readable message. */
export async function suggest(text: string, k = 5, signal?: AbortSignal): Promise<Suggestion[]> {
  let response: Response
  try {
    response = await fetch('/api/suggest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, k }),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new Error('Kunne ikke kontakte serveren')
  }

  if (!response.ok) {
    throw new Error(await errorMessage(response))
  }
  const data: SuggestResponse = await response.json()
  return data.suggestions
}

async function errorMessage(response: Response): Promise<string> {
  // FastAPI errors look like {"detail": "..."}; use that text when there is one.
  try {
    const body = await response.json()
    if (typeof body?.detail === 'string') return body.detail
  } catch {
    // not JSON
  }
  return `Serverfejl (${response.status})`
}
