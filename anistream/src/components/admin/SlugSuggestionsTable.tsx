"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import {
  acceptSlugSuggestion,
  denySlugSuggestion,
  getSlugSuggestions,
  type SlugSuggestion,
  type SlugSuggestionPage,
  type SuggestionStatus,
} from "@/app/actions/slug-suggestions";
import { getSuggestionMismatches, type SuggestionFact } from "./suggestion-mismatches";
import styles from "./SlugSuggestionsTable.module.css";

const SOURCE_URLS = {
  animeav1: (slug: string) => `https://animeav1.com/media/${encodeURIComponent(slug)}`,
  jkanime: (slug: string) => `https://jkanime.net/${encodeURIComponent(slug)}/`,
} as const;

interface Props {
  initialPage: SlugSuggestionPage;
}

function Fact({ value, mismatch }: { value: string | number | null; mismatch: boolean }) {
  return <span className={mismatch ? styles.mismatch : undefined}>{value ?? "—"}</span>;
}

function SuggestionRow({ suggestion, onDecision }: {
  suggestion: SlugSuggestion;
  onDecision: (id: string, status: SuggestionStatus) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mismatches = getSuggestionMismatches(suggestion);

  async function decide(decision: "accept" | "deny") {
    setBusy(true);
    setError(null);
    try {
      const result = decision === "accept"
        ? await acceptSlugSuggestion(suggestion.id)
        : await denySlugSuggestion(suggestion.id);
      onDecision(suggestion.id, result.status);
      if (decision === "accept") {
        setError(`Accepted — ${result.episodes_ingested ?? 0} episodes ingested.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  const sourceUrl = SOURCE_URLS[suggestion.source](suggestion.slug);
  return (
    <tr>
      <td><Link href={`/series/${encodeURIComponent(suggestion.series_id)}`}>{suggestion.series_title ?? suggestion.series_id}</Link></td>
      <td>{suggestion.source}</td>
      <td><a href={sourceUrl} target="_blank" rel="noreferrer">{suggestion.slug}</a></td>
      <td>{suggestion.page_title ?? "—"}</td>
      <td>{suggestion.score ?? "—"}</td>
      <td>
        <div className={styles.comparison}>
          {(["type", "year", "episodes"] as const).map((fact) => {
            const pageValue = fact === "type" ? suggestion.page_type : fact === "year" ? suggestion.page_year : suggestion.page_episodes;
            const jikanValue = fact === "type" ? suggestion.jikan_type : fact === "year" ? suggestion.jikan_year : suggestion.jikan_episodes;
            return <div key={fact} className={styles.factRow}>
              <strong>{fact === "episodes" ? "Episodes" : fact}</strong>
              <span>Page: <Fact value={pageValue} mismatch={mismatches.has(fact as SuggestionFact)} /></span>
              <span>Jikan: <Fact value={jikanValue} mismatch={mismatches.has(fact as SuggestionFact)} /></span>
            </div>;
          })}
        </div>
      </td>
      <td><pre className={styles.checks}>{JSON.stringify(suggestion.checks, null, 2)}</pre></td>
      <td>
        {suggestion.status === "pending" ? <div className={styles.actions}>
          <button disabled={busy} onClick={() => void decide("accept")}>{busy ? "Working…" : "Accept"}</button>
          <button disabled={busy} onClick={() => void decide("deny")}>{busy ? "Working…" : "Deny"}</button>
        </div> : suggestion.status}
        {error && <p className={styles.rowMessage} role="status">{error}</p>}
      </td>
    </tr>
  );
}

export default function SlugSuggestionsTable({ initialPage }: Props) {
  const [result, setResult] = useState(initialPage);
  const [status, setStatus] = useState<SuggestionStatus>("pending");
  const [loading, startTransition] = useTransition();

  function load(nextStatus: SuggestionStatus, nextPage: number) {
    startTransition(async () => {
      const next = await getSlugSuggestions(nextStatus, nextPage);
      setStatus(nextStatus);
      setResult(next);
    });
  }

  function updateRow(id: string, nextStatus: SuggestionStatus) {
    setResult((current) => ({
      ...current,
      items: current.items.map((item) => item.id === id ? { ...item, status: nextStatus } : item),
    }));
  }

  const pageCount = Math.max(1, Math.ceil(result.total / result.per_page));
  return <section className={styles.container}>
    <div className={styles.toolbar}>
      <label>Status <select value={status} disabled={loading} onChange={(event) => load(event.target.value as SuggestionStatus, 1)}>
        <option value="pending">Pending</option><option value="accepted">Accepted</option><option value="denied">Denied</option>
      </select></label>
      <span>{result.total} suggestions</span>
    </div>
    <div className={styles.tableWrap}>
      <table className={styles.table}>
        <thead><tr><th>Series</th><th>Source</th><th>Suggested slug</th><th>Page title</th><th>Score</th><th>Page vs Jikan</th><th>Checks</th><th>Decision</th></tr></thead>
        <tbody>{result.items.map((item) => <SuggestionRow key={item.id} suggestion={item} onDecision={updateRow} />)}</tbody>
      </table>
      {result.items.length === 0 && <p className={styles.empty}>No suggestions found.</p>}
    </div>
    <div className={styles.pagination}>
      <button disabled={loading || result.page <= 1} onClick={() => load(status, result.page - 1)}>Previous</button>
      <span>Page {result.page} of {pageCount}</span>
      <button disabled={loading || result.page >= pageCount} onClick={() => load(status, result.page + 1)}>Next</button>
    </div>
  </section>;
}
