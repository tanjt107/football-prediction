import { SimulationsView } from "@/components/SimulationsView";
import { getSimulationsPageData } from "@/lib/supabase";

export const revalidate = 300;

export default async function SimulationsPage() {
  const { leagues, championOdds } = await getSimulationsPageData();
  return <SimulationsView leagues={leagues} championOdds={championOdds} />;
}
