import { useState, useEffect } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { loginSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { ROLES } from "@/utils/constants";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";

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
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center px-4 py-12">
      <Card className="w-full max-w-md shadow-elevated">
        <CardHeader className="text-center">
          <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="76" height="76" alt="Raíz Andina" className="mx-auto mb-2 h-[76px] w-[76px] rounded-full" />
          <CardTitle>Iniciar sesión</CardTitle>
          <CardDescription>Ingresa con tu cuenta de Raíz Andina</CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <Alert variant="error" className="mb-4">
              {error}
            </Alert>
          )}
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <FormField label="Correo electrónico" required error={errors.email?.message}>
              <Input
                type="email"
                placeholder="tucorreo@ejemplo.com"
                {...register("email")}
                error={errors.email}
              />
            </FormField>
            <FormField label="Contraseña" required error={errors.password?.message}>
              <Input
                type="password"
                placeholder="••••••••"
                {...register("password")}
                error={errors.password}
              />
            </FormField>
            <Button type="submit" variant="orange" className="w-full" disabled={loading}>
              {loading ? <Spinner size="sm" /> : "Ingresar"}
            </Button>
          </form>
          <p className="text-center text-sm text-brand-muted mt-4">
            <Link to="/olvide-contrasena" className="text-brand-orange hover:underline">
              ¿Olvidaste tu contraseña?
            </Link>
          </p>
          <p className="text-center text-sm text-brand-muted mt-4">
            ¿No tienes cuenta?{" "}
            <Link to="/registro" className="text-brand-orange hover:underline font-medium">
              Regístrate
            </Link>
          </p>
          <p className="text-center text-sm text-brand-muted mt-2">
            <Link to="/" className="text-brand-orange hover:underline">
              ← Volver a la carta
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
