import { MatchListView } from "@/components/MatchListView";
import { getUpcomingMatches } from "@/lib/supabase";

export const revalidate = 300;

export default async function MatchesPage({
  searchParams,
}: {
  searchParams: Promise<{ view?: string }>;
}) {
  const [sp, matches] = await Promise.all([searchParams, getUpcomingMatches()]);
  const initialView = sp.view === "spotlight" ? "spotlight" : "all";
  return <MatchListView mode="upcoming" matches={matches} initialView={initialView} />;
}
