import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Navbar } from "@/components/layout/Navbar";
import { FidelizacionEnVivo } from "@/components/fidelizacion/FidelizacionEnVivo";
import { Footer } from "@/components/layout/Footer";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { ROLES } from "@/utils/constants";

import LoginPage from "@/pages/LoginPage";
import RegistroPage from "@/pages/RegistroPage";
import OlvideContrasenaPage from "@/pages/OlvideContrasenaPage";
import RestablecerContrasenaPage from "@/pages/RestablecerContrasenaPage";
import SeleccionarSedePage from "@/pages/SeleccionarSedePage";
import CartaDigitalPage from "@/pages/CartaDigitalPage";
import CarritoPage from "@/pages/CarritoPage";
import CheckoutPage from "@/pages/CheckoutPage";
import PagoPedidoPage from "@/pages/PagoPedidoPage";
import ConfirmacionPedidoPage from "@/pages/ConfirmacionPedidoPage";
import SeguimientoPedidoPage from "@/pages/SeguimientoPedidoPage";
import MiCuentaPage from "@/pages/MiCuentaPage";
import ReservasPage from "@/pages/ReservasPage";
import ReservaDetallePage from "@/pages/ReservaDetallePage";
import ListaEsperaPage from "@/pages/ListaEsperaPage";
import ComprobantePage from "@/pages/ComprobantePage";
import TakeawayPage from "@/pages/TakeawayPage";
import EstadoPedidoPage from "@/pages/EstadoPedidoPage";
import TableroCocinaPage from "@/pages/cocina/TableroCocinaPage";
import AdminSedeLayout from "@/pages/admin/AdminSedeLayout";
import AdminSedeProductosPage from "@/pages/admin/AdminSedeProductosPage";
import AdminSedePedidosPage from "@/pages/admin/AdminSedePedidosPage";
import AdminSedeInventarioPage from "@/pages/admin/AdminSedeInventarioPage";
import AdminSedeAlertasPage from "@/pages/admin/AdminSedeAlertasPage";
import AdminSedeMesasPage from "@/pages/admin/AdminSedeMesasPage";
import AdminSedeReportesPage from "@/pages/admin/AdminSedeReportesPage";
import AdminSedePortadaPage from "@/pages/admin/AdminSedePortadaPage";
import AdminSedeCategoriasPage from "@/pages/admin/AdminSedeCategoriasPage";
import MozoPage from "@/pages/mozo/MozoPage";
import SuperAdminLayout from "@/pages/admin/SuperAdminLayout";
import SuperAdminSedesPage from "@/pages/admin/SuperAdminSedesPage";
import SuperAdminCuentasPage from "@/pages/admin/SuperAdminCuentasPage";
import SuperAdminParametrosPage from "@/pages/admin/SuperAdminParametrosPage";
import SuperAdminAuditoriaPage from "@/pages/admin/SuperAdminAuditoriaPage";
import SuperAdminFidelizacionPage from "@/pages/admin/SuperAdminFidelizacionPage";
import SuperAdminReportesPage from "@/pages/admin/SuperAdminReportesPage";

import AsistenteRaiz from "@/components/chatbot/AsistenteRaiz";

const DevStylesPage = import.meta.env.DEV ? lazy(() => import("@/pages/DevStylesPage")) : null;

function PublicLayout({ children }) {
  return (
    <div className="v1-public flex flex-col min-h-screen">
      <Navbar />
      <main className="flex-1">{children}</main>
      <Footer />
      <AsistenteRaiz />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <FidelizacionEnVivo />
      <Routes>
        {DevStylesPage && <Route path="/dev/estilos" element={<Suspense fallback={null}><DevStylesPage /></Suspense>} />}
        {/* Rutas públicas — carta, reservas y takeaway siguen siendo las del
            proyecto heredado hasta el Paso 9; aquí solo se reorganiza el
            ruteo de Auth y se agrega la selección de sede (RF-MEN-00). */}
        <Route
          path="/"
          element={
            <PublicLayout>
              <CartaDigitalPage />
            </PublicLayout>
          }
        />
        <Route
          path="/reservas"
          element={
            <PublicLayout>
              <ReservasPage />
            </PublicLayout>
          }
        />
        <Route
          path="/reservas/codigo"
          element={
            <PublicLayout>
              <ReservaDetallePage />
            </PublicLayout>
          }
        />
        <Route
          path="/reservas/codigo/:codigo"
          element={
            <PublicLayout>
              <ReservaDetallePage />
            </PublicLayout>
          }
        />
        <Route
          path="/reservas/lista-espera/:id"
          element={
            <PublicLayout>
              <ListaEsperaPage />
            </PublicLayout>
          }
        />
        <Route
          path="/takeaway"
          element={
            <PublicLayout>
              <TakeawayPage />
            </PublicLayout>
          }
        />
        <Route
          path="/takeaway/estado/:codigo"
          element={
            <PublicLayout>
              <EstadoPedidoPage />
            </PublicLayout>
          }
        />
        <Route
          path="/elegir-sede"
          element={
            <PublicLayout>
              <SeleccionarSedePage />
            </PublicLayout>
          }
        />
        {/* Carrito y datos del pedido (RF-PED-01 a 03, HU-18/19): públicos
            a propósito, un invitado sin sesión puede pedir (RF-AUT-06). */}
        <Route
          path="/carrito"
          element={
            <PublicLayout>
              <CarritoPage />
            </PublicLayout>
          }
        />
        <Route
          path="/checkout"
          element={
            <PublicLayout>
              <CheckoutPage />
            </PublicLayout>
          }
        />
        <Route
          path="/pedido/confirmacion"
          element={
            <PublicLayout>
              <ConfirmacionPedidoPage />
            </PublicLayout>
          }
        />
        {/* Pago (Paso 11, RF-PAG-01) y seguimiento en tiempo real (RF-PED-05,
            RF-PAG-02) — públicos, igual criterio que /checkout. */}
        <Route
          path="/checkout/pago"
          element={
            <PublicLayout>
              <PagoPedidoPage />
            </PublicLayout>
          }
        />
        <Route
          path="/pedido/:codigo/comprobante"
          element={
            <PublicLayout>
              <ComprobantePage />
            </PublicLayout>
          }
        />
        <Route
          path="/pedido/:codigo/seguimiento"
          element={
            <PublicLayout>
              <SeguimientoPedidoPage />
            </PublicLayout>
          }
        />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/registro" element={<RegistroPage />} />
        {/* Recuperar contraseña (Paso 15, RF-AUT-07): públicas, sin sesión. */}
        <Route path="/olvide-contrasena" element={<OlvideContrasenaPage />} />
        <Route path="/restablecer-contrasena" element={<RestablecerContrasenaPage />} />

        {/* Cliente autenticado (RF-AUT-02). */}
        <Route element={<ProtectedRoute roles={[ROLES.CLIENTE]} />}>
          <Route
            path="/mi-cuenta"
            element={
              <PublicLayout>
                <MiCuentaPage />
              </PublicLayout>
            }
          />
        </Route>

        {/* Cocina y Administrador de Sede comparten el tablero de pedidos
            (RF-KDS). El backend además filtra todo por sede_id del token —
            el frontend solo evita ofrecer estas rutas a quien no corresponde. */}
        <Route element={<ProtectedRoute roles={[ROLES.COCINA, ROLES.ADMIN_SEDE]} />}>
          <Route path="/cocina" element={<TableroCocinaPage />} />
        </Route>

        {/* Atención en mesa (ADR-13): experiencia del Mozo, solo de su sede. */}
        <Route element={<ProtectedRoute roles={[ROLES.MOZO]} />}>
          <Route path="/mozo" element={<MozoPage />} />
        </Route>

        {/* Panel de Administrador de Sede (Paso 13, RF-MEN-03/04/05,
            RF-PED-07, RF-KDS-06): productos y pedidos de la sede propia.
            SUPER_ADMIN también entra acá para administrar una sede puntual
            (con selector, ver AdminSedeLayout) — es distinto de su panel
            multisede de /super-admin. */}
        <Route element={<ProtectedRoute roles={[ROLES.ADMIN_SEDE, ROLES.SUPER_ADMIN]} />}>
          <Route path="/admin/sede" element={<AdminSedeLayout />}>
            <Route index element={<Navigate to="productos" replace />} />
            <Route path="productos" element={<AdminSedeProductosPage />} />
            <Route path="pedidos" element={<AdminSedePedidosPage />} />
            <Route path="inventario" element={<AdminSedeInventarioPage />} />
            <Route path="mesas" element={<AdminSedeMesasPage />} />
            <Route path="alertas" element={<AdminSedeAlertasPage />} />
            <Route path="reportes" element={<AdminSedeReportesPage />} />
            <Route path="categorias" element={<AdminSedeCategoriasPage />} />
            <Route path="portada" element={<AdminSedePortadaPage />} />
          </Route>
        </Route>

        {/* Súper Admin (Paso 14, RF-ADM-01, RF-AUT-08): gestión de las 3
            sedes y de las cuentas de personal. Parámetros del sistema (Paso 15,
            RF-ADM-06). Auditoría, dashboard con gráficos y reportes
            consolidados son Fase 3 (RF-ADM-02 a 05). */}
        <Route element={<ProtectedRoute roles={[ROLES.SUPER_ADMIN]} />}>
          <Route path="/super-admin" element={<SuperAdminLayout />}>
            <Route index element={<Navigate to="sedes" replace />} />
            <Route path="sedes" element={<SuperAdminSedesPage />} />
            <Route path="usuarios" element={<SuperAdminCuentasPage />} />
            <Route path="parametros" element={<SuperAdminParametrosPage />} />
            <Route path="fidelizacion" element={<SuperAdminFidelizacionPage />} />
            <Route path="auditoria" element={<SuperAdminAuditoriaPage />} />
            <Route path="reportes" element={<SuperAdminReportesPage />} />
          </Route>
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
