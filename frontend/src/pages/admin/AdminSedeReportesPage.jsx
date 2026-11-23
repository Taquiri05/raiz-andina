import { useOutletContext } from "react-router-dom";
import ReportesVentasPage from "@/pages/admin/ReportesVentasPage";

export default function AdminSedeReportesPage() {
  const { sedeId } = useOutletContext();
  return <ReportesVentasPage sedeIdInicial={sedeId} />;
}
