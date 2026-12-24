import { redirect } from "next/navigation";
import type { Metadata } from "next";
import { auth } from "@/auth";
import { getSlugSuggestions } from "@/app/actions/slug-suggestions";
import { AdminNav } from "@/components/admin/AdminNav";
import SlugSuggestionsTable from "@/components/admin/SlugSuggestionsTable";
import styles from "../admin.module.css";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Slug Suggestions", robots: { index: false, follow: false } };

export default async function SuggestionsPage() {
  const session = await auth();
  if (!session) redirect("/login");
  if (session.user.role !== "ADMIN") {
    return <div className="page-content"><div className={`card ${styles.cardAdmin}`}>
      <h1 className={styles.title}>Access denied</h1>
      <p className={styles.subtitle}>This page is restricted to admins.</p>
    </div></div>;
  }

  const suggestions = await getSlugSuggestions();
  return <div className="page-content">
    <AdminNav />
    <div className={`card ${styles.cardAdmin}`}>
      <div className={styles.header}>
        <h1 className={styles.title}>Slug Suggestions</h1>
        <p className={styles.subtitle}>Review source matches and their validation evidence before accepting or denying.</p>
      </div>
      <SlugSuggestionsTable initialPage={suggestions} />
    </div>
  </div>;
}
