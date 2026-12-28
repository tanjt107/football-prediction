import { ValuePicksView } from "@/components/ValuePicksView";
import { getValuePageData } from "@/lib/supabase";

export const revalidate = 300;

export default async function ValuePage() {
  const { picks, championOdds } = await getValuePageData();
  return <ValuePicksView picks={picks} championOdds={championOdds} />;
}
