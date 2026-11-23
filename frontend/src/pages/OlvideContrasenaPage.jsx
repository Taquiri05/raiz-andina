import { useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { olvideContrasenaSchema } from "@/schemas/authSchema";
import { authService } from "@/services/authService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";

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
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center px-4 py-12">
      <Card className="w-full max-w-md shadow-elevated" data-animar-entrada>
        <CardHeader className="text-center">
          <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="76" height="76" alt="Raíz Andina" className="mx-auto mb-2 h-[76px] w-[76px] rounded-full" />
          <CardTitle>{enviado ? "Revisa tu correo" : "¿Olvidaste tu contraseña?"}</CardTitle>
          <CardDescription>
            {enviado
              ? "Te enviamos las instrucciones."
              : "Escribe tu correo y te enviaremos un enlace para elegir una nueva."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {enviado ? (
            <div data-animar-entrada data-estado="enviado">
              <Alert variant="success">
                Si <strong>{enviado}</strong> está registrado, te enviamos un enlace para restablecer
                tu contraseña. Vale 30 minutos y solo se puede usar una vez.
              </Alert>
            </div>
          ) : (
            <>
              {error && (
                <div className="mb-4" data-animar-entrada>
                  <Alert variant="error">{error}</Alert>
                </div>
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
                <Button type="submit" variant="orange" className="w-full" disabled={loading}>
                  {loading ? <Spinner size="sm" /> : "Enviar enlace"}
                </Button>
              </form>
            </>
          )}
          <p className="text-center text-sm text-brand-muted mt-6">
            <Link to="/login" className="text-brand-orange hover:underline">
              ← Volver a iniciar sesión
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
