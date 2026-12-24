import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/auth", () => ({ auth: vi.fn().mockResolvedValue({ user: { role: "ADMIN", email: "admin@example.com" } }) }));
vi.mock("@/lib/internal-token", () => ({ mintInternalToken: vi.fn().mockResolvedValue("admin-token") }));
vi.mock("@/lib/flask-client", () => ({ flaskAuthGet: vi.fn(), flaskAuthPost: vi.fn() }));

import { flaskAuthPost } from "@/lib/flask-client";
import { acceptSlugSuggestion } from "./slug-suggestions";

describe("acceptSlugSuggestion", () => {
  beforeEach(() => vi.clearAllMocks());

  it("returns the successful decision including ingested episode count", async () => {
    vi.mocked(flaskAuthPost).mockResolvedValue(new Response(JSON.stringify({ id: "s1", status: "accepted", episodes_ingested: 12 }), { status: 200 }));
    await expect(acceptSlugSuggestion("s1")).resolves.toEqual({ id: "s1", status: "accepted", episodes_ingested: 12 });
    expect(flaskAuthPost).toHaveBeenCalledWith("/api/admin/slug-suggestions/accept", "admin-token", { id: "s1" });
  });

  it("surfaces a 409 refusal message verbatim", async () => {
    const reason = "Cannot accept: shared-slug offset is undeterminable";
    vi.mocked(flaskAuthPost).mockResolvedValue(new Response(JSON.stringify({ error: reason, reason: "ambiguous_shared_slug_offset" }), { status: 409 }));
    await expect(acceptSlugSuggestion("s1")).rejects.toThrow(reason);
  });

  it("turns a non-JSON response into a readable error", async () => {
    vi.mocked(flaskAuthPost).mockResolvedValue(new Response("<html>timeout</html>", { status: 502 }));
    await expect(acceptSlugSuggestion("s1")).rejects.toThrow("Slug suggestion request failed (502): upstream timeout or non-JSON response");
  });
});
