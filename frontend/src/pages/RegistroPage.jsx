import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { LockKeyhole, Mail, Phone, UserRound } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { registroSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { AuthInput, AuthLayout, AuthLink, AuthSubmit } from "@/components/auth/AuthLayout";
import { InputCelular } from "@/components/ui/InputCelular";
import { FormField } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Spinner";

export default function RegistroPage() {
  const navigate = useNavigate();
  const { login } = useAuthStore();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(registroSchema) });

  const onSubmit = async (data) => {
    setLoading(true);
    setError("");
    try {
      const datos = { ...data };
      if (!datos.telefono) delete datos.telefono;

      const resultado = await authService.registro(datos);
      // RF-AUT-01 / HU-01 CA1: el cliente queda con sesión iniciada al registrarse.
      login(resultado);
      navigate("/", { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      title="Crear cuenta"
      description="Regístrate para pedir en Raíz Andina"
      footer={(
        <>
          <p>¿Ya tienes cuenta? <AuthLink to="/login">Inicia sesión</AuthLink></p>
          <p><AuthLink to="/" back>Volver a la carta</AuthLink></p>
        </>
      )}
    >
      {error && <Alert className="auth-message">{error}</Alert>}
      <form onSubmit={handleSubmit(onSubmit)} className="auth-form">
        <FormField label="Nombre completo" required error={errors.nombre?.message}>
          <AuthInput
            icon={UserRound}
            autoComplete="name"
            placeholder="Juan Pérez"
            aria-required="true"
            {...register("nombre")}
          />
        </FormField>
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
        <FormField label="Teléfono (opcional)" error={errors.telefono?.message}>
          <AuthInput icon={Phone} control={InputCelular} type="tel" {...register("telefono")} />
        </FormField>
        <FormField label="Contraseña" required error={errors.password?.message}>
          <AuthInput
            icon={LockKeyhole}
            type="password"
            autoComplete="new-password"
            placeholder="Mínimo 8 caracteres"
            aria-required="true"
            {...register("password")}
          />
        </FormField>
        <AuthSubmit loading={loading} pending="Creando cuenta…">Crear cuenta</AuthSubmit>
      </form>
    </AuthLayout>
  );
}
