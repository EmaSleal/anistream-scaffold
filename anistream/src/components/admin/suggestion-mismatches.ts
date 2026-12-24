export interface SuggestionFacts {
  page_type: string | null;
  page_year: number | null;
  page_episodes: number | null;
  jikan_type: string | null;
  jikan_year: number | null;
  jikan_episodes: number | null;
}

export type SuggestionFact = "type" | "year" | "episodes";

export function getSuggestionMismatches(facts: SuggestionFacts): Set<SuggestionFact> {
  const mismatches = new Set<SuggestionFact>();
  if (facts.page_type && facts.jikan_type && facts.page_type !== facts.jikan_type) mismatches.add("type");
  if (facts.page_year != null && facts.jikan_year != null && facts.page_year !== facts.jikan_year) mismatches.add("year");
  if (facts.page_episodes != null && facts.jikan_episodes != null && facts.page_episodes !== facts.jikan_episodes) mismatches.add("episodes");
  return mismatches;
}
