// WHAT: the row shape and a small helper for the AI race recap page (Phase 20).
// The recap is written ahead of time by `hammer recaps` (Python + local Ollama) and saved as a file per race.

export interface Recap { // One race's recap file.
  session_key: number // Which race.
  facts: string[] // The computed facts the LLM was given (the only allowed source of numbers).
  text: string // The recap shown to readers.
  source: 'llm' | 'facts' // llm = a draft passed the number check; facts = every draft failed, so the facts are shown.
  tries: number // How many drafts it took.
}

export function splitNumbers(text: string): { text: string; num: boolean }[] { // Cuts text into plain and number parts,
  return text.split(/(\d+(?:[.:]\d+)*)/).filter(Boolean).map((t) => ({ text: t, num: /^\d/.test(t) })) // so numbers can be highlighted.
}
