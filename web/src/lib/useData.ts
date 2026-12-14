// WHAT: one hook every page uses to load its data: const { data, error } = useData(() => laps(key), [key]).
// WHY: before this, each page repeated the same useState + useEffect + catch lines. It also ignores an answer that
//      arrives after the page moved on to another race (otherwise the old race could flash in).
import { useEffect, useState } from 'react' // React's state and side-effect hooks.

export function useData<T>(load: () => Promise<T>, deps: unknown[]): { data: T | null; error: string } { // The hook: give it a loader and what it depends on.
  const [state, setState] = useState<{ data: T | null; error: string }>({ data: null, error: '' }) // Nothing yet.
  useEffect(() => { // Runs when deps change (e.g. a new race key).
    let current = true // Becomes false when deps change again or the page closes.
    setState({ data: null, error: '' }) // Show "loading" for the new request.
    load().then((data) => current && setState({ data, error: '' })) // Keep the answer only if still wanted.
      .catch((e) => current && setState({ data: null, error: String(e) })) // Same for errors.
    return () => { current = false } // Cancel: ignore whatever arrives later.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the caller lists what the load depends on.
  }, deps) // Run again when the race (or other input) changes.
  return state // The data, or the error.
}
