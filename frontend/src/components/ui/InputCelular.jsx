import { forwardRef } from "react";
import { Input } from "@/components/ui/Input";
import { EJEMPLO_CELULAR, mascaraCelular, mascaraDigitos } from "@/utils/peru";

/**
 * Campo de celular peruano con máscara "987 654 321" (acepta el prefijo +51). Se usa igual que `Input`:
 * `{...register("telefono")}` o `value`/`onChange`. El valor guardado se normaliza a 9 dígitos en el esquema.
 * `mascara` permite otra máscara (p. ej. la de Yape en modo prueba, que admite 111111111).
 */
export const InputCelular = forwardRef(({ onChange, mascara = mascaraCelular, placeholder = EJEMPLO_CELULAR, ...props }, ref) => (
  <Input
    ref={ref}
    type="tel"
    inputMode="tel"
    autoComplete="tel"
    maxLength={16}
    placeholder={placeholder}
    onChange={(e) => {
      e.target.value = mascara(e.target.value);
      onChange?.(e);
    }}
    {...props}
  />
));
InputCelular.displayName = "InputCelular";

/** Campo de solo dígitos con tope (DNI: 8, RUC: 11). */
export const InputDigitos = forwardRef(({ onChange, maximo, ...props }, ref) => (
  <Input
    ref={ref}
    inputMode="numeric"
    autoComplete="off"
    maxLength={maximo}
    onChange={(e) => {
      e.target.value = mascaraDigitos(maximo)(e.target.value);
      onChange?.(e);
    }}
    {...props}
  />
));
InputDigitos.displayName = "InputDigitos";
