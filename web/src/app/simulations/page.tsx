import { SimulationsView } from "@/components/SimulationsView";
import { getChampionOdds, getSimulations } from "@/lib/supabase";

export const revalidate = 300;

export default async function SimulationsPage() {
  const leagues = await getSimulations();
  const championOdds = await getChampionOdds(leagues);
  return <SimulationsView leagues={leagues} championOdds={championOdds} />;
}
