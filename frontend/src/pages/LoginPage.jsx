import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { LockKeyhole, Mail } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { loginSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { ROLES } from "@/utils/constants";
import { AuthInput, AuthLayout, AuthLink, AuthSubmit } from "@/components/auth/AuthLayout";
import { FormField } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Spinner";

/** A dónde manda a cada rol tras iniciar sesión (ADR-09: tres experiencias por rol). */
function rutaSegunRol(rol) {
  switch (rol) {
    case ROLES.SUPER_ADMIN:
      return "/super-admin";
    case ROLES.ADMIN_SEDE:
      return "/admin/sede/pedidos";
    case ROLES.COCINA:
      return "/cocina";
    case ROLES.MOZO:
      return "/mozo";
    default:
      return "/";
  }
}

export default function LoginPage() {
  const navigate = useNavigate();
  const { login, isAuthenticated, usuario } = useAuthStore();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(loginSchema) });

  useEffect(() => {
    if (isAuthenticated) {
      navigate(rutaSegunRol(usuario?.rol), { replace: true });
    }
  }, [isAuthenticated, usuario, navigate]);

  const onSubmit = async (data) => {
    setLoading(true);
    setError("");
    try {
      const resultado = await authService.login(data.email, data.password);
      login(resultado);
      navigate(rutaSegunRol(resultado.usuario.rol), { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title="Iniciar sesión"
      description="Ingresa con tu cuenta de Raíz Andina"
      footer={(
        <>
          <p><AuthLink to="/olvide-contrasena">¿Olvidaste tu contraseña?</AuthLink></p>
          <p>¿No tienes cuenta? <AuthLink to="/registro">Regístrate</AuthLink></p>
          <p><AuthLink to="/" back>Volver a la carta</AuthLink></p>
        </>
      )}
    >
      {error && <Alert className="auth-message">{error}</Alert>}
      <form onSubmit={handleSubmit(onSubmit)} className="auth-form">
        <FormField label="Correo electrónico" required error={errors.email?.message}>
          <AuthInput
            icon={Mail}
            type="email"
            autoComplete="username"
            placeholder="tucorreo@ejemplo.com"
            aria-required="true"
            {...register("email")}
          />
        </FormField>
        <FormField label="Contraseña" required error={errors.password?.message}>
          <AuthInput
            icon={LockKeyhole}
            type="password"
            autoComplete="current-password"
            placeholder="••••••••"
            aria-required="true"
            {...register("password")}
          />
        </FormField>
        <AuthSubmit loading={loading} pending="Ingresando…">Ingresar</AuthSubmit>
      </form>
    </AuthLayout>
  );
}
