import { describe, expect, it } from "vitest";
import { getSuggestionMismatches } from "./suggestion-mismatches";

describe("getSuggestionMismatches", () => {
  it("flags only comparable facts that differ", () => {
    expect(getSuggestionMismatches({
      page_type: "TV", page_year: 2024, page_episodes: 12,
      jikan_type: "Movie", jikan_year: 2023, jikan_episodes: 12,
    })).toEqual(new Set(["type", "year"]));
  });

  it("does not treat missing facts as mismatches", () => {
    expect(getSuggestionMismatches({
      page_type: null, page_year: null, page_episodes: null,
      jikan_type: "TV", jikan_year: 2024, jikan_episodes: 12,
    })).toEqual(new Set());
  });
});
