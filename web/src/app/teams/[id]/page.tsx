import { notFound } from "next/navigation";
import { TeamDetailView } from "@/components/TeamDetailView";
import { getTeamDetail } from "@/lib/supabase";

export const revalidate = 300;

export default async function TeamDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const data = await getTeamDetail(Number(id));
  if (!data) notFound();
  return <TeamDetailView data={data} />;
}
