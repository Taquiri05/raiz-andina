import { formatearHora12 } from "@/utils/fechaHora";
import { formatearHorario12 } from "@/utils/fechaHora";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Pencil, Eye, EyeOff, Building2 } from "lucide-react";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { sedeSchema } from "@/schemas/sedeSchema";
import { Modal } from "@/components/admin/AdminCards";
import { InterruptorInactivos } from "@/components/admin/InterruptorInactivos";
import { separarInactivos } from "@/utils/inactivos";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { formatearTelefono, mascaraCelular } from "@/utils/peru";
import { FormField } from "@/components/ui/Label";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import { EmptyState, LoadingPage, Alert, Spinner } from "@/components/ui/Spinner";

/**
 * /super-admin/sedes — CRUD de sedes (RF-ADM-01). Desactivar una sede la
 * saca del selector de sede del cliente y de la carta pública (RF-MEN-00,
 * `sede_service.listar_sedes_activas`), sin borrar sus datos.
 */
// Teléfono de sede: celular (987 654 321) o fijo con código de ciudad (066 312 345); solo se limpia lo que no es dígito.
const mascaraTelefonoSede = (valor) => (String(valor).trim().startsWith("0") ? String(valor).replace(/[^\d\s()+-]/g, "").slice(0, 16) : mascaraCelular(valor));

export default function SuperAdminSedesPage() {
  const [sedes, setSedes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editando, setEditando] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());
  const [verInactivas, setVerInactivas] = useState(false);
  const { visibles, inactivos: inactivas } = separarInactivos(sedes, (s) => s.activa, verInactivas);

  const form = useForm({ resolver: zodResolver(sedeSchema) });

  const cargar = async () => {
    setLoading(true);
    setError("");
    try {
      setSedes(await sedeService.listarAdmin());
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    cargar();
  }, []);

  const abrirCrear = () => {
    setEditando(null);
    form.reset({ nombre: "", direccion: "", telefono: "", hora_apertura: "11:00", hora_cierre: "22:00" });
    setModalOpen(true);
  };

  const abrirEditar = (sede) => {
    setEditando(sede);
    form.reset({
      nombre: sede.nombre,
      direccion: sede.direccion,
      telefono: sede.telefono || "",
      hora_apertura: sede.hora_apertura,
      hora_cierre: sede.hora_cierre,
    });
    setModalOpen(true);
  };

  const onSubmit = async (datos) => {
    setSubmitting(true);
    try {
      if (editando) {
        await sedeService.actualizar(editando.id, datos);
      } else {
        await sedeService.crear(datos);
      }
      setModalOpen(false);
      await cargar();
    } catch (err) {
      if (err.response?.data?.campo === "nombre") {
        form.setError("nombre", { message: err.response.data.error });
      } else {
        setError(getErrorMessage(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const toggleActiva = async (sede) => {
    setIdsEnVuelo((prev) => new Set(prev).add(sede.id));
    try {
      const actualizada = await sedeService.cambiarEstado(sede.id, !sede.activa);
      setSedes((prev) => prev.map((s) => (s.id === sede.id ? actualizada : s)));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIdsEnVuelo((prev) => {
        const copia = new Set(prev);
        copia.delete(sede.id);
        return copia;
      });
    }
  };

  if (loading) return <LoadingPage message="Cargando sedes..." />;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="font-display text-xl font-bold text-brand-brick">Sedes</h2>
        <Button variant="orange" onClick={abrirCrear}>
          <Plus className="h-4 w-4" />
          Nueva sede
        </Button>
      </div>

      {error && <Alert variant="error" className="mb-4">{error}</Alert>}

      <div className="mb-4 empty:hidden">
        <InterruptorInactivos genero="f" inactivos={inactivas} activo={verInactivas} onCambiar={setVerInactivas} />
      </div>

      {visibles.length === 0 ? (
        <EmptyState
          icon={Building2}
          title={sedes.length === 0 ? "Todavía no hay sedes" : "No hay sedes activas"}
          description={
            sedes.length === 0
              ? "Crea la primera sede para que los clientes puedan consultar la carta."
              : "Todas las sedes están inactivas. Usa «Ver inactivas» para verlas o crea una nueva."
          }
        />
      ) : (
        <div className="grid gap-3">
          {visibles.map((s) => {
            const enVuelo = idsEnVuelo.has(s.id);
            return (
              <Card key={s.id} data-sede={s.nombre} data-activa={s.activa}>
                <CardContent className="pt-6 flex items-center gap-4 flex-wrap">
                  <div className="h-12 w-12 shrink-0 rounded-lg bg-brand-cream flex items-center justify-center">
                    <Building2 className="h-5 w-5 text-brand-orange" />
                  </div>
                  <div className="flex-1 min-w-[200px]">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="font-semibold text-brand-brick">{s.nombre}</h3>
                      <Badge variant={s.activa ? "success" : "danger"}>
                        {s.activa ? "Activa" : "Inactiva"}
                      </Badge>
                    </div>
                    <p className="text-sm text-brand-muted">
                      {s.direccion} · {formatearHorario12(s.hora_apertura, s.hora_cierre)}
                      {s.telefono && ` · ${formatearTelefono(s.telefono)}`}
                    </p>
                  </div>
                  <div className="flex w-full flex-wrap gap-2 pt-1 sm:w-auto sm:justify-end">
                    <Button
                      variant="outline"
                      size="sm"
                      className="min-h-11"
                      onClick={() => abrirEditar(s)}
                      disabled={enVuelo}
                      aria-label={`Editar sede ${s.nombre}`}
                      title={`Editar sede ${s.nombre}`}
                    >
                      <Pencil className="h-4 w-4" />
                      Editar
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => toggleActiva(s)}
                      disabled={enVuelo}
                      className="min-h-11"
                      title={s.activa ? "Desactivar" : "Activar"}
                      aria-label={`${s.activa ? "Desactivar" : "Activar"} sede ${s.nombre}`}
                    >
                      {enVuelo ? <Spinner size="sm" /> : s.activa ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      {s.activa ? "Desactivar" : "Activar"}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editando ? "Editar sede" : "Nueva sede"}>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
          <FormField label="Nombre" required error={form.formState.errors.nombre?.message}>
            <Input {...form.register("nombre")} />
          </FormField>
          <FormField label="Dirección" required error={form.formState.errors.direccion?.message}>
            <Input {...form.register("direccion")} />
          </FormField>
          <FormField label="Teléfono" error={form.formState.errors.telefono?.message}>
            <InputCelular {...form.register("telefono")} mascara={mascaraTelefonoSede} error={form.formState.errors.telefono} />
          </FormField>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <FormField label="Hora de apertura" required error={form.formState.errors.hora_apertura?.message}>
                <Input type="time" {...form.register("hora_apertura")} />
              </FormField>
              {formatearHora12(form.watch("hora_apertura")) && (
                <p className="mt-1 text-sm text-brand-muted" data-hora-12>{formatearHora12(form.watch("hora_apertura"))}</p>
              )}
            </div>
            <div>
              <FormField label="Hora de cierre" required error={form.formState.errors.hora_cierre?.message}>
                <Input type="time" {...form.register("hora_cierre")} />
              </FormField>
              {formatearHora12(form.watch("hora_cierre")) && (
                <p className="mt-1 text-sm text-brand-muted" data-hora-12>{formatearHora12(form.watch("hora_cierre"))}</p>
              )}
            </div>
          </div>
          <Button type="submit" variant="orange" className="w-full" disabled={submitting}>
            {submitting ? <Spinner size="sm" /> : editando ? "Guardar cambios" : "Crear sede"}
          </Button>
        </form>
      </Modal>
    </div>
  );
}
