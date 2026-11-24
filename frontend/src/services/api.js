import axios from "axios";
import { useAuthStore } from "@/store/authStore";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:5000/api",
  headers: { "Content-Type": "application/json" },
});

// Autenticación: solo agrega el access token si la petición no trajo ya un
// Authorization propio — authService.refresh() manda el refresh token a
// mano precisamente para este caso (POST /auth/refresh exige el refresh
// token, no el access token que el store tiene guardado).
api.interceptors.request.use((config) => {
  if (!config.headers.Authorization) {
    const { accessToken } = useAuthStore.getState();
    if (accessToken) {
      config.headers.Authorization = `Bearer ${accessToken}`;
    }
  }
  return config;
});

function irALogin() {
  if (!window.location.pathname.includes("/login")) {
    window.location.href = "/login";
  }
}

// RF-AUT-03: ante un 401, intenta renovar el access token una sola vez con
// el refresh token guardado y reintenta la petición original. Si el propio
// /auth/refresh falla (refresh token vencido o revocado, RF-AUT-04), cierra
// la sesión y manda al login — igual que cuando no hay refresh token.
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const esRutaDeRefresh = originalRequest?.url?.includes("/auth/refresh");

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !esRutaDeRefresh &&
      useAuthStore.getState().refreshToken
    ) {
      originalRequest._retry = true;
      try {
        const nuevoToken = await useAuthStore.getState().refrescarToken();
        originalRequest.headers.Authorization = `Bearer ${nuevoToken}`;
        return api(originalRequest);
      } catch {
        useAuthStore.getState().logout();
        irALogin();
        return Promise.reject(error);
      }
    }

    if (error.response?.status === 401) {
      useAuthStore.getState().logout();
      irALogin();
    }

    return Promise.reject(error);
  }
);

export default api;

const MENSAJES_HTTP = {
  400: "No pudimos procesar la solicitud. Revisa los datos e inténtalo nuevamente.",
  401: "Tu sesión venció. Ingresa nuevamente para continuar.",
  403: "No tienes permiso para realizar esta acción.",
  404: "No encontramos la información solicitada.",
  409: "No se pudo completar la acción porque los datos cambiaron. Actualiza la página e inténtalo nuevamente.",
  422: "Revisa los datos ingresados e inténtalo nuevamente.",
  429: "Has realizado demasiados intentos. Espera un momento antes de volver a intentarlo.",
};

function esErrorDeRed(error) {
  const mensaje = String(error?.message || "").toLowerCase();
  return (
    ["ERR_NETWORK", "ECONNABORTED", "ETIMEDOUT"].includes(error?.code) ||
    /network|networkerror|failed to fetch|load failed|timeout|connection|offline/.test(mensaje)
  );
}

/**
 * Nunca expone mensajes técnicos de Axios o SDKs a clientes. Los errores
 * validados por la API ya vienen redactados en español; para red, HTTP y SDK
 * se muestra una alternativa clara y accionable.
 */
export function getErrorMessage(error, fallback = "Ocurrió un problema. Inténtalo nuevamente.") {
  const mensajeServidor = error?.response?.data?.error;
  if (typeof mensajeServidor === "string" && mensajeServidor.trim()) return mensajeServidor;

  if (esErrorDeRed(error)) {
    return "No pudimos conectarnos al servidor. Revisa tu conexión e inténtalo nuevamente.";
  }

  const estado = error?.response?.status;
  if (estado >= 500) {
    return "El servicio no está disponible en este momento. Inténtalo nuevamente en unos minutos.";
  }
  if (MENSAJES_HTTP[estado]) return MENSAJES_HTTP[estado];

  return fallback;
}
