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
