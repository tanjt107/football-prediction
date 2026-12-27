import { MatchListView } from "@/components/MatchListView";
import { getUpcomingMatches } from "@/lib/supabase";

export const revalidate = 300;

export default async function MatchesPage() {
  const matches = await getUpcomingMatches();
  return <MatchListView mode="upcoming" matches={matches} />;
}
