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

/** A row in the suggestion list: a search result or the LLM's choice (with its confidence). */
export type SuggestionRow = Omit<Suggestion, 'score'> & {
  confidence?: Classification['confidence'] | null
}

/** A document's result in the same form as a Classification, so the list can show either. */
export interface Recommendation {
  code: string
  main_group: string
  group: string
  title: string
  action: string | null
  action_title: string | null
  confidence: Classification['confidence'] | null // null: no judgement (documents)
  reason: string
  source: Classification['source'] | 'document'
  alternatives: Suggestion[]
}
