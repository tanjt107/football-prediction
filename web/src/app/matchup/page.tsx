import { MatchupView } from "@/components/MatchupView";
import { getRankings } from "@/lib/supabase";

export const revalidate = 300;

export default async function MatchupPage() {
  return <MatchupView data={await getRankings()} />;
}
