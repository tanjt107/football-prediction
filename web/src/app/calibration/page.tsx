import { CalibrationView } from "@/components/CalibrationView";
import { getCalibration } from "@/lib/supabase";

export const revalidate = 60;

export default async function CalibrationPage() {
  const rows = await getCalibration();
  return <CalibrationView rows={rows} />;
}
