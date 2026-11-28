import { useState } from "react";
import { Mail } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { olvideContrasenaSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { AuthInput, AuthLayout, AuthLink, AuthSubmit } from "@/components/auth/AuthLayout";
import { FormField } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Spinner";

/**
 * /olvide-contrasena — Pide el enlace de recuperación (RF-AUT-07, HU-06).
 * El backend responde igual exista o no el correo (CA3), así que esta
 * pantalla también: nunca dice si el correo está registrado.
 */
export default function OlvideContrasenaPage() {
  const [enviado, setEnviado] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(olvideContrasenaSchema) });

  const onSubmit = async ({ email }) => {
    setLoading(true);
    setError("");
    try {
      await authService.recuperar(email);
      setEnviado(email);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title={enviado ? "Revisa tu correo" : "¿Olvidaste tu contraseña?"}
      description={enviado ? "Recibimos tu solicitud." : "Escribe tu correo para solicitar un enlace de recuperación."}
      footer={<AuthLink to="/login" back>Volver a iniciar sesión</AuthLink>}
    >
      {enviado ? (
        <Alert variant="success" data-estado="enviado">
          Si <strong>{enviado}</strong> está registrado, te enviamos un enlace para restablecer
          tu contraseña. Vale 30 minutos y solo se puede usar una vez.
        </Alert>
      ) : (
        <>
          {error && <Alert className="auth-message">{error}</Alert>}
          <form onSubmit={handleSubmit(onSubmit)} className="auth-form">
            <FormField label="Correo electrónico" required error={errors.email?.message}>
              <AuthInput
                icon={Mail}
                type="email"
                autoComplete="email"
                placeholder="tucorreo@ejemplo.com"
                aria-required="true"
                {...register("email")}
              />
            </FormField>
            <AuthSubmit loading={loading} pending="Enviando enlace…">Enviar enlace</AuthSubmit>
          </form>
        </>
      )}
    </AuthLayout>
  );
}
