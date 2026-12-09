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

export interface DocumentSuggestion extends Suggestion {
  hits: number // how many chunks of the document this emne was a top result in
}

/** Top emner for an uploaded document, from POST /api/classify-document. */
export interface DocumentResult {
  filename: string
  characters: number
  chunks: number
  truncated: boolean // true if only the start of the document was read
  suggestions: DocumentSuggestion[] // search ranking, best first
  classification: Omit<Classification, 'alternatives'> | null // the LLM's choice; null when off
}

/** What a recommendation card shows: a /api/classify answer or a document's top emne. */
export interface Recommendation {
  code: string
  title: string
  action: string | null
  confidence: Classification['confidence'] | null // null: no judgement (documents)
  reason: string
  source: Classification['source'] | 'document'
  alternatives: Suggestion[]
}
