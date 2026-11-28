import { useState } from "react";
import { ChevronRight, CircleUserRound, LockKeyhole, LogOut, Mail, Settings, Star, Trophy, UserRound } from "lucide-react";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Spinner";
import { useCerrarSesion } from "@/hooks/useCerrarSesion";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { formatearNombre } from "@/utils/nombres";
import { formatearTelefono } from "@/utils/peru";

function CambiarContrasena({ onClose, onSuccess }) {
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);

  const guardar = async (evento) => {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    const actual = datos.get("actual");
    const nueva = datos.get("nueva");
    if (nueva !== datos.get("confirmar") || actual === nueva) {
      setError(actual === nueva ? "Elige una contraseña distinta de la actual." : "Las contraseñas nuevas no coinciden.");
      return;
    }
    setError("");
    setGuardando(true);
    try {
      await authService.cambiarPassword(actual, nueva);
      onSuccess();
    } catch (err) {
      setError(getErrorMessage(err));
      setGuardando(false);
    }
  };

  return (
    <Modal open title="Cambiar contraseña" onClose={() => { if (!guardando) onClose(); }}>
      <form onSubmit={guardar} className="space-y-4">
        <div>
          <Label htmlFor="cuenta-clave-actual">Contraseña actual</Label>
          <Input id="cuenta-clave-actual" name="actual" type="password" autoComplete="current-password" required />
        </div>
        <div>
          <Label htmlFor="cuenta-clave-nueva">Contraseña nueva</Label>
          <Input id="cuenta-clave-nueva" name="nueva" type="password" autoComplete="new-password" minLength={8} maxLength={128} required aria-describedby="cuenta-clave-ayuda" />
          <p id="cuenta-clave-ayuda" className="mt-1 text-sm text-brand-muted">Utiliza al menos 8 caracteres.</p>
        </div>
        <div>
          <Label htmlFor="cuenta-clave-confirmar">Confirmar contraseña nueva</Label>
          <Input id="cuenta-clave-confirmar" name="confirmar" type="password" autoComplete="new-password" minLength={8} maxLength={128} required />
        </div>
        {error && <Alert variant="error">{error}</Alert>}
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={guardando}>Cancelar</Button>
          <Button type="submit" disabled={guardando}>{guardando ? "Guardando…" : "Guardar contraseña"}</Button>
        </div>
      </form>
    </Modal>
  );
}

export function PerfilCliente({ perfil, cuentaPuntos }) {
  const { cerrarSesion, cerrando } = useCerrarSesion();
  const [dialogo, setDialogo] = useState(null);
  const [aviso, setAviso] = useState("");
  const nombre = formatearNombre(perfil.nombre);
  const iniciales = (nombre || "?").split(/\s+/).slice(0, 2).map((parte) => parte[0]).join("").toUpperCase();

  return (
    <div className="cuenta-perfil-grilla">
      <section className="cuenta-panel cuenta-perfil" aria-labelledby="cuenta-perfil-titulo">
        <h2 id="cuenta-perfil-titulo" className="cuenta-franja"><CircleUserRound aria-hidden="true" /> Mi perfil</h2>
        <div className="cuenta-panel-cuerpo cuenta-perfil-cuerpo">
          <div className="cuenta-identidad">
            <span className="cuenta-avatar" aria-hidden="true">{iniciales}</span>
            <div>
              <p className="cuenta-nombre">{nombre}</p>
              <p className="cuenta-correo"><Mail aria-hidden="true" /> <span>{perfil.email}</span></p>
            </div>
          </div>
          {cuentaPuntos && (
            <dl className="cuenta-perfil-puntos" data-resumen-puntos>
              <div>
                <dt><Trophy aria-hidden="true" /> Nivel</dt>
                <dd>{cuentaPuntos.nivel_etiqueta}</dd>
              </div>
              <div>
                <dt><Star aria-hidden="true" /> Puntos</dt>
                <dd>{cuentaPuntos.saldo_puntos}</dd>
              </div>
            </dl>
          )}
        </div>
      </section>

      <section className="cuenta-panel" aria-labelledby="cuenta-acciones-titulo">
        <h2 id="cuenta-acciones-titulo" className="cuenta-franja"><Settings aria-hidden="true" /> Acciones de cuenta</h2>
        <div className="cuenta-panel-cuerpo cuenta-acciones">
          <button type="button" onClick={() => setDialogo("datos")}><UserRound aria-hidden="true" /> Ver mis datos <ChevronRight aria-hidden="true" /></button>
          <button type="button" onClick={() => { setAviso(""); setDialogo("clave"); }}><LockKeyhole aria-hidden="true" /> Cambiar contraseña <ChevronRight aria-hidden="true" /></button>
          <button type="button" onClick={cerrarSesion} disabled={cerrando}><LogOut aria-hidden="true" /> {cerrando ? "Cerrando sesión…" : "Cerrar sesión"} <ChevronRight aria-hidden="true" /></button>
          {aviso && <Alert variant="success">{aviso}</Alert>}
        </div>
      </section>

      {dialogo === "datos" && (
        <Modal open title="Mis datos" onClose={() => setDialogo(null)}>
          <dl className="cuenta-datos">
            <div><dt>Nombre</dt><dd>{nombre}</dd></div>
            <div><dt>Correo electrónico</dt><dd>{perfil.email}</dd></div>
            {perfil.telefono && <div><dt>Teléfono</dt><dd>{formatearTelefono(perfil.telefono)}</dd></div>}
          </dl>
          <Button type="button" variant="outline" className="mt-4" onClick={() => setDialogo(null)}>Volver a mi cuenta</Button>
        </Modal>
      )}
      {dialogo === "clave" && (
        <CambiarContrasena
          onClose={() => setDialogo(null)}
          onSuccess={() => { setDialogo(null); setAviso("Contraseña actualizada."); }}
        />
      )}
    </div>
  );
}
