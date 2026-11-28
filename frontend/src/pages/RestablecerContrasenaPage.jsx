import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { LockKeyhole } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { restablecerContrasenaSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { AuthInput, AuthLayout, AuthLink, AuthSubmit } from "@/components/auth/AuthLayout";
import { FormField } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Spinner";

/**
 * /restablecer-contrasena?token=... — Elige la nueva contraseña (RF-AUT-07,
 * HU-06 CA2). El token viaja en la URL del correo; el backend rechaza uno
 * inexistente, ya usado o vencido y este formulario muestra ese error.
 */
export default function RestablecerContrasenaPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";
  const [listo, setListo] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(restablecerContrasenaSchema) });

  const onSubmit = async ({ password }) => {
    setLoading(true);
    setError("");
    try {
      await authService.restablecer(token, password);
      setListo(true);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title={listo ? "Contraseña actualizada" : "Nueva contraseña"}
      description={listo ? "Ya puedes iniciar sesión con tu nueva contraseña." : "Elige una contraseña nueva para tu cuenta."}
      footer={!listo && <AuthLink to="/login" back>Volver a iniciar sesión</AuthLink>}
    >
      {listo ? (
        <div data-estado="restablecida">
          <AuthLink to="/login" primary>Ir a iniciar sesión</AuthLink>
        </div>
      ) : !token ? (
        <div data-estado="sin-token">
          <Alert className="auth-message">
            El enlace está incompleto. Abre el enlace del correo o solicita uno nuevo.
          </Alert>
          <AuthLink to="/olvide-contrasena" primary>Solicitar un enlace nuevo</AuthLink>
        </div>
      ) : (
        <>
          {error && (
            <div className="auth-message">
              <Alert>{error}</Alert>
              <AuthLink to="/olvide-contrasena">Solicitar un enlace nuevo</AuthLink>
            </div>
          )}
          <form onSubmit={handleSubmit(onSubmit)} className="auth-form">
            <FormField label="Nueva contraseña" required error={errors.password?.message}>
              <AuthInput
                icon={LockKeyhole}
                type="password"
                visibilityTarget="nueva contraseña"
                placeholder="Mínimo 8 caracteres"
                autoComplete="new-password"
                aria-required="true"
                {...register("password")}
              />
            </FormField>
            <FormField label="Confirmar contraseña" required error={errors.confirmar?.message}>
              <AuthInput
                icon={LockKeyhole}
                type="password"
                visibilityTarget="confirmación de contraseña"
                placeholder="Repite la contraseña"
                autoComplete="new-password"
                aria-required="true"
                {...register("confirmar")}
              />
            </FormField>
            <AuthSubmit loading={loading} pending="Actualizando contraseña…">Restablecer contraseña</AuthSubmit>
          </form>
        </>
      )}
    </AuthLayout>
  );
}
