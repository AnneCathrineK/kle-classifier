/** One suggested KLE emne, as returned by POST /api/suggest. */
export interface Suggestion {
  code: string // e.g. "02.34.02"
  main_group: string // hovedgruppe title, e.g. "Byggeri"
  group: string // gruppe title
  title: string // emne title, e.g. "Byggetilladelse"
  score: number // cosine similarity, higher is better
}

export interface SuggestResponse {
  suggestions: Suggestion[]
}

export interface Crumb {
  code: string
  title: string
}

/** One KLE code with its place in the hierarchy, from GET /api/subjects/{code}. */
export interface SubjectDetail {
  code: string
  title: string
  breadcrumb: Crumb[] // hovedgruppe first, the code itself last
  description: string // KL's guidance; plain text with line breaks, may be empty
}

/** A KLE code with its title; enough to select it and show its details. */
export type SubjectRef = Pick<Suggestion, 'code' | 'title'>

/** The recommended emne for a text, from POST /api/classify. */
export interface Classification {
  code: string
  title: string
  action: string | null // handlingsfacet code, e.g. "G01"
  confidence: 'high' | 'medium' | 'low'
  reason: string // short explanation in Danish
  source: 'llm' | 'search' // "search": the LLM gave no answer, this is the top search result
  alternatives: Suggestion[] // the other candidates, best first
}
