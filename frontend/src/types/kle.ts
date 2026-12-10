// The app's names for the API's types. API shapes come from the backend's OpenAPI
// document (src/api-generated/schema.d.ts, `npm run generate-api`); field docs are there.
// Only frontend-only types are written out by hand.
import type { components } from '../api-generated/schema'

type Schemas = components['schemas']

/** One suggested KLE emne, from POST /api/suggest (also the alternatives elsewhere). */
export type Suggestion = Schemas['SuggestionOut']

export type SuggestResponse = Schemas['SuggestResponse']

export type Crumb = Schemas['CrumbOut']

/** One KLE code with its place in the hierarchy, from GET /api/subjects/{code}. */
export type SubjectDetail = Schemas['SubjectOut']

/** The recommended emne for a text, from POST /api/classify. */
export type Classification = Schemas['ClassifyResponse']

export type DocumentSuggestion = Schemas['DocumentSuggestionOut']

/** Top emner for an uploaded document, from POST /api/classify-document. */
export type DocumentResult = Schemas['DocumentResponse']

/** A KLE code with its title; enough to select it and show its details. */
export type SubjectRef = Pick<Suggestion, 'code' | 'title'>

/** A row in the suggestion list: a search result or the LLM's choice (with the extra fields). */
export type SuggestionRow = Omit<Suggestion, 'score'> &
  Partial<Pick<Classification, 'action' | 'action_title' | 'confidence'>>

/** What the document's recommendation card shows. */
export interface Recommendation {
  code: string
  title: string
  action: string | null
  action_title: string | null
  confidence: Classification['confidence'] | null // null: no judgement (documents)
  reason: string
  source: Classification['source'] | 'document'
  alternatives: Suggestion[]
}
