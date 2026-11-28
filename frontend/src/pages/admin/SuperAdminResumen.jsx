import { useEffect, useState } from "react";
import { BarChart3, Gift, Store, Users } from "lucide-react";
import { adminService } from "@/services/adminService";
import { fidelizacionService } from "@/services/fidelizacionService";
import { usuarioService } from "@/services/usuarioService";
import { soloPersonal } from "@/utils/cuentas";

const formato = new Intl.NumberFormat("es-PE");
const METRICAS = [
  { clave: "sedes", titulo: "Sedes registradas", icono: Store, tono: "terracota" },
  { clave: "cuentas", titulo: "Cuentas de sede", icono: Users, tono: "ciruela" },
  { clave: "cupones", titulo: "Cupones activos", icono: Gift, tono: "ambar" },
  { clave: "accesos", titulo: "Accesos auditados", icono: BarChart3, tono: "azul" },
];

export function SuperAdminResumen({ totalSedes, totalActivas }) {
  const [totales, setTotales] = useState({});

  useEffect(() => {
    let vigente = true;
    const cargar = async (clave, consultar) => {
      try {
        const valor = await consultar();
        if (vigente) setTotales((actual) => ({ ...actual, [clave]: Number.isInteger(valor) ? valor : null }));
      } catch {
        if (vigente) setTotales((actual) => ({ ...actual, [clave]: null }));
      }
    };
    cargar("cuentas", async () => soloPersonal(await usuarioService.listar()).filter((cuenta) => cuenta.sede_id != null).length);
    cargar("cupones", async () => (await fidelizacionService.catalogoAdmin()).filter((item) => item.activo).length);
    cargar("accesos", async () => (await adminService.listarAuditoria({ accion: "LOGIN", per_page: 1 })).total);
    return () => { vigente = false; };
  }, []);

  const valores = { ...totales, sedes: totalSedes };

  return (
    <section aria-label="Resumen administrativo" className="super-admin-resumen">
      {METRICAS.map(({ clave, titulo, icono: Icono, tono }) => {
        const valor = valores[clave];
        return (
          <div key={clave} className="super-admin-metrica" data-tono={tono}>
            <span className="super-admin-emblema" aria-hidden="true"><Icono /></span>
            <div className="super-admin-cifra">
              <p>{titulo}</p>
              <div className="super-admin-cifra-datos">
                {typeof valor === "number" ? <strong>{formato.format(valor)}</strong> : (
                  <span className="super-admin-cifra-estado">{valor === undefined ? "Cargando…" : "No disponible"}</span>
                )}
                {clave === "sedes" && typeof totalActivas === "number" && (
                  <span className="super-admin-insignia" data-activa={totalActivas > 0}>
                    {formato.format(totalActivas)} {totalActivas === 1 ? "activa" : "activas"}
                  </span>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </section>
  );
}
