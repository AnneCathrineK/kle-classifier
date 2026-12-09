import type {
  Classification,
  DocumentResult,
  SubjectDetail,
  SuggestResponse,
  Suggestion,
} from '../types/kle'

/** Ask the backend for the k best KLE emner for a text. Throws Error with a readable message. */
export async function suggest(text: string, k = 5, signal?: AbortSignal): Promise<Suggestion[]> {
  const data = await request<SuggestResponse>('/api/suggest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, k }),
    signal,
  })
  return data.suggestions
}

/** Ask the backend to recommend one KLE emne for a text. Can take up to ~10 s with the LLM. */
export async function classify(text: string, signal?: AbortSignal): Promise<Classification> {
  return request<Classification>('/api/classify', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
    signal,
  })
}

/** Upload a PDF, DOCX or TXT file and get the most relevant emner for the whole document. */
export async function classifyDocument(file: File, signal?: AbortSignal): Promise<DocumentResult> {
  const body = new FormData()
  body.append('file', file)
  // No Content-Type header: the browser sets multipart/form-data with its boundary.
  return request<DocumentResult>('/api/classify-document', { method: 'POST', body, signal })
}

/** Breadcrumb and description for one KLE code. Throws Error with a readable message. */
export async function getSubject(code: string, signal?: AbortSignal): Promise<SubjectDetail> {
  return request<SubjectDetail>(`/api/subjects/${encodeURIComponent(code)}`, { signal })
}

async function request<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new Error('Kunne ikke kontakte serveren')
  }

  if (!response.ok) {
    throw new Error(await errorMessage(response))
  }
  return response.json()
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
