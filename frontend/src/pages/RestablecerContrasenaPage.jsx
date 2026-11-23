import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { restablecerContrasenaSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";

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
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center px-4 py-12">
      <Card className="w-full max-w-md shadow-elevated" data-animar-entrada>
        <CardHeader className="text-center">
          <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="76" height="76" alt="Raíz Andina" className="mx-auto mb-2 h-[76px] w-[76px] rounded-full" />
          <CardTitle>{listo ? "Contraseña actualizada" : "Nueva contraseña"}</CardTitle>
          <CardDescription>
            {listo ? "Ya puedes iniciar sesión con tu nueva contraseña." : "Elige una contraseña nueva para tu cuenta."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {listo ? (
            <div data-animar-entrada data-estado="restablecida">
              <Link to="/login">
                <Button variant="orange" className="w-full">
                  Ir a iniciar sesión
                </Button>
              </Link>
            </div>
          ) : !token ? (
            <div data-estado="sin-token">
              <Alert variant="error">
                El enlace está incompleto. Abre el enlace del correo o solicita uno nuevo.
              </Alert>
              <p className="text-center text-sm mt-4">
                <Link to="/olvide-contrasena" className="text-brand-orange hover:underline font-medium">
                  Solicitar un enlace nuevo
                </Link>
              </p>
            </div>
          ) : (
            <>
              {error && (
                <div className="mb-4" data-animar-entrada>
                  <Alert variant="error">{error}</Alert>
                  <p className="text-center text-sm mt-3">
                    <Link to="/olvide-contrasena" className="text-brand-orange hover:underline font-medium">
                      Solicitar un enlace nuevo
                    </Link>
                  </p>
                </div>
              )}
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
                <FormField label="Nueva contraseña" required error={errors.password?.message}>
                  <Input
                    type="password"
                    placeholder="Mínimo 8 caracteres"
                    autoComplete="new-password"
                    {...register("password")}
                    error={errors.password}
                  />
                </FormField>
                <FormField label="Confirmar contraseña" required error={errors.confirmar?.message}>
                  <Input
                    type="password"
                    placeholder="Repite la contraseña"
                    autoComplete="new-password"
                    {...register("confirmar")}
                    error={errors.confirmar}
                  />
                </FormField>
                <Button type="submit" variant="orange" className="w-full" disabled={loading}>
                  {loading ? <Spinner size="sm" /> : "Restablecer contraseña"}
                </Button>
              </form>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
