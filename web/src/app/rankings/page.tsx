import { RankingsView } from "@/components/RankingsView";
import { getRankings } from "@/lib/supabase";

export const revalidate = 300;

export default async function RankingsPage() {
  const data = await getRankings();
  return <RankingsView data={data} />;
}
