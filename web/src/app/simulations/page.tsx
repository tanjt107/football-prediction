import { SimulationsView } from "@/components/SimulationsView";
import { getSimulations } from "@/lib/supabase";

export const revalidate = 300;

export default async function SimulationsPage() {
  const leagues = await getSimulations();
  return <SimulationsView leagues={leagues} />;
}
