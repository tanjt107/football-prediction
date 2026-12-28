import { ValuePicksView } from "@/components/ValuePicksView";
import { getValuePicks } from "@/lib/supabase";

export const revalidate = 300;

export default async function ValuePage() {
  const picks = await getValuePicks();
  return <ValuePicksView picks={picks} />;
}
