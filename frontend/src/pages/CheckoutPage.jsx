import { Navigate } from "react-router-dom";

/** Conserva enlaces y marcadores previos, sin agregar una pantalla al flujo. */
export default function CheckoutPage() {
  return <Navigate to="/carrito" replace />;
}
