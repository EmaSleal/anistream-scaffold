"use server";

import type { JWT } from "next-auth/jwt";
import { auth } from "@/auth";
import { flaskAuthGet, flaskAuthPost } from "@/lib/flask-client";
import { mintInternalToken } from "@/lib/internal-token";

export type SuggestionStatus = "pending" | "accepted" | "denied";

export interface SlugSuggestion {
  id: string;
  series_id: string;
  source: "animeav1" | "jkanime";
  slug: string;
  status: SuggestionStatus;
  page_title: string | null;
  score: number | null;
  page_type: string | null;
  page_year: number | null;
  page_episodes: number | null;
  jikan_type: string | null;
  jikan_year: number | null;
  jikan_episodes: number | null;
  checks: Record<string, unknown>;
  series_title?: string;
}

export interface SlugSuggestionPage {
  items: SlugSuggestion[];
  total: number;
  page: number;
  per_page: number;
}

export interface SuggestionDecision {
  id: string;
  status: "accepted" | "denied";
  episodes_ingested?: number;
}

async function getAdminToken(): Promise<string> {
  const session = await auth();
  if (session?.user?.role !== "ADMIN") throw new Error("Unauthorized");
  const token: JWT = { sub: session.user.email || "unknown", role: "ADMIN" };
  return mintInternalToken(token);
}

async function parseResponse<T>(res: Response): Promise<T> {
  let data: unknown;
  try {
    data = JSON.parse(await res.text());
  } catch {
    throw new Error(`Slug suggestion request failed (${res.status}): upstream timeout or non-JSON response`);
  }
  if (!res.ok) {
    const message = (data as { error?: string } | null)?.error ?? "unknown error";
    throw new Error(message);
  }
  return data as T;
}

export async function getSlugSuggestions(
  status: SuggestionStatus = "pending",
  page = 1,
): Promise<SlugSuggestionPage> {
  const token = await getAdminToken();
  const params = new URLSearchParams({ status, page: String(page), per_page: "20" });
  const res = await flaskAuthGet(`/api/admin/slug-suggestions?${params}`, token);
  const result = await parseResponse<SlugSuggestionPage>(res);
  result.items = await Promise.all(result.items.map(async (item) => {
    try {
      const seriesRes = await flaskAuthGet(`/api/series/${encodeURIComponent(item.series_id)}`, token);
      if (!seriesRes.ok) return { ...item, series_title: item.series_id };
      const series = await seriesRes.json() as { title?: string };
      return { ...item, series_title: series.title || item.series_id };
    } catch {
      return { ...item, series_title: item.series_id };
    }
  }));
  return result;
}

async function decideSuggestion(id: string, decision: "accept" | "deny"): Promise<SuggestionDecision> {
  const token = await getAdminToken();
  const res = await flaskAuthPost(`/api/admin/slug-suggestions/${decision}`, token, { id });
  return parseResponse<SuggestionDecision>(res);
}

export async function acceptSlugSuggestion(id: string): Promise<SuggestionDecision> {
  return decideSuggestion(id, "accept");
}

export async function denySlugSuggestion(id: string): Promise<SuggestionDecision> {
  return decideSuggestion(id, "deny");
}
