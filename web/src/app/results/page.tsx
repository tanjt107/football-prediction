import { MatchListView } from "@/components/MatchListView";
import { getResults } from "@/lib/supabase";

export const revalidate = 300;

function isoDate(d: Date) {
  return d.toISOString().slice(0, 10);
}

export default async function ResultsPage({
  searchParams,
}: {
  searchParams: Promise<{ start?: string; end?: string }>;
}) {
  const sp = await searchParams;
  const now = new Date();
  const endDate = sp.end || isoDate(now);
  const startDate = sp.start || isoDate(new Date(now.getTime() - 7 * 86400_000));
  const matches = await getResults(`${startDate}T00:00:00Z`, `${endDate}T23:59:59Z`);
  return <MatchListView mode="results" matches={matches} startDate={startDate} endDate={endDate} />;
}
