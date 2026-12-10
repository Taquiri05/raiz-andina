import http from "k6/http";
import exec from "k6/execution";
import { check, sleep } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";

const marca = __ENV.RAIZ_K6_MARCA || "";
const escenario = __ENV.RAIZ_K6_ESCENARIO || "normal";
const nivel = Number(__ENV.RAIZ_K6_VUS || "10");
const segundos = Number(__ENV.RAIZ_K6_SEGUNDOS || "25");
if (![1, 10, 50, 100, 250, 500, 1000, 2000].includes(nivel)
  || !Number.isInteger(segundos) || segundos < 10 || segundos > 300) {
  throw new Error("Nivel o duración fuera del laboratorio autorizado.");
}
const ipModo = __ENV.RAIZ_K6_IP || "distribuida";
const fallo = __ENV.RAIZ_K6_FALLO || "503";
const api = ["http://127.0.0.1:6501", "http://127.0.0.1:6502"];
const sim = "http://127.0.0.1:6503";
const admitidas = new Counter("chat_admitidas");
const limitadas = new Counter("chat_429_esperadas");
const degradadas = new Counter("chat_503_fallo_simulado");
const inesperados = new Rate("chat_errores_inesperados");
const transacciones = new Counter("reservas_creadas_aisladas");
const continuidadErrores = new Rate("continuidad_errores");
const recuperacion = new Rate("groq_recuperacion");
const contratoFallo = new Rate("groq_fallo_controlado");
const muestras = new Counter("cupos_muestras");
const contextoOk = new Rate("contexto_entre_replicas");
const latencia = new Trend("chat_latencia", true);
const latenciaTx = new Trend("reserva_latencia", true);
const cupos = new Trend("cupos_redis");
const groqActivas = new Trend("groq_activas");
const cpu = new Trend("replica_cpu_s");
let conversacion = null;

const carga = { executor: "constant-vus", vus: nivel, duration: segundos + "s", exec: "chat" };
const muestreo = { executor: "constant-vus", vus: 1, duration: segundos + "s", exec: "muestra" };
const saludOtro = new Rate("otro_visitante_admitido");
const rendimientoNegocio = new Trend("negocio_ms", true);
const erroresNegocio = new Rate("negocio_error");
const llamadasIA = new Trend("groq_llamadas_total");
const picoIA = new Trend("groq_pico");
const redisOps = new Trend("redis_operaciones_segundo");
const redisMem = new Trend("redis_memoria_bytes");
const redisRechazos = new Trend("redis_conexiones_rechazadas");
const sqliteMs = new Trend("sqlite_ms_acumulados");
const sqliteConsultas = new Trend("sqlite_consultas_acumuladas");
const escenarios = {
  humo: { chat: carga, negocio: { executor: "per-vu-iterations", vus: 1, iterations: 1, exec: "negocio" }, muestra: muestreo },
  nivel: {
    chat: carga, muestra: muestreo,
    ...(__ENV.RAIZ_K6_IP === "fija" ? { otro: { executor: "per-vu-iterations", vus: 1, iterations: 1,
      startTime: Math.floor(segundos / 2) + "s", exec: "otroVisitante" } } : {}),
  },
  continuidad: {
    chat: { ...carga, startTime: "25s", gracefulStop: "5s" },
    muestra: { ...muestreo, duration: segundos + 55 + "s" },
    antes: { executor: "constant-arrival-rate", rate: 1, timeUnit: "5s", duration: "25s", preAllocatedVUs: 2, exec: "negocio" },
    durante: { executor: "constant-arrival-rate", rate: 1, timeUnit: "5s", duration: segundos + "s", startTime: "25s", preAllocatedVUs: 2, exec: "negocio" },
    despues: { executor: "constant-arrival-rate", rate: 1, timeUnit: "5s", duration: "25s", startTime: segundos + 30 + "s", preAllocatedVUs: 2, exec: "negocio" },
  },
  normal: {
    chat: { executor: "constant-arrival-rate", rate: 1, timeUnit: "10s", duration: "2m", preAllocatedVUs: 2, exec: "chat" },
    muestra: { ...muestreo, duration: "2m" },
  },
  saturacion: {
    chat: { executor: "ramping-vus", startVUs: 0, exec: "chat", stages: [
      { duration: "2m", target: 200 }, { duration: "2m", target: 500 },
      { duration: "2m", target: 1000 }, { duration: "2m", target: 2000 },
      { duration: "5m", target: 2000 }, { duration: "1m", target: 0 },
    ] },
    muestra: { executor: "constant-vus", vus: 1, duration: "14m", exec: "muestra" },
  },
  aislamiento: {
    chat: { executor: "constant-vus", vus: 40, duration: "3m", exec: "chat" },
    negocio: { executor: "constant-arrival-rate", rate: 6, timeUnit: "1m", preAllocatedVUs: 2, duration: "3m", exec: "negocio" },
    muestra: { executor: "constant-vus", vus: 1, duration: "3m", exec: "muestra" },
  },
  referencia: {
    negocio: { executor: "constant-arrival-rate", rate: 6, timeUnit: "1m", preAllocatedVUs: 2, duration: "3m", exec: "negocio" },
  },
  fallo: { fallo: { executor: "per-vu-iterations", vus: 1, iterations: 1, maxDuration: "90s", exec: "probarFallo" } },
  replicas: {
    chat: { executor: "constant-vus", vus: 2, duration: "2m", exec: "chat" },
    muestra: { executor: "constant-vus", vus: 1, duration: "2m", exec: "muestra" },
  },
};

if (!/^[0-9a-f]{32}$/.test(marca) || !Object.prototype.hasOwnProperty.call(escenarios, escenario) || !["fija", "distribuida"].includes(ipModo)) {
  throw new Error("Define RAIZ_K6_MARCA y selecciona un escenario e IP válidos.");
}
if ((escenario === "saturacion" || nivel === 2000) && __ENV.RAIZ_K6_AUTORIZAR_2000 !== "SI") {
  throw new Error("La ejecución de 2.000 VU requiere autorización expresa.");
}
if (!["lento", "timeout", "429", "500", "503", "malformado", "segunda_invalida"].includes(fallo)) {
  throw new Error("Fallo simulado inválido.");
}

const thresholds = {};
if (!["referencia", "aislamiento"].includes(escenario)) thresholds.chat_errores_inesperados = ["rate<0.01"];
if (["normal", "replicas"].includes(escenario)) {
  thresholds.chat_admitidas = ["count>0"];
  thresholds.chat_latencia = ["p(95)<2000", "p(99)<2500"];
}
if (escenario === "saturacion") {
  thresholds.chat_admitidas = ["count>0"];
  thresholds.chat_429_esperadas = ["count>0"];
  thresholds.cupos_redis = ["max<=4"];
  thresholds.cupos_muestras = ["count>0"];
}
if (["referencia", "aislamiento"].includes(escenario)) {
  thresholds.continuidad_errores = ["rate<0.01"];
  thresholds.reservas_creadas_aisladas = ["count>0"];
  thresholds.reserva_latencia = ["p(95)<1000"];
}
if (escenario === "aislamiento") thresholds.chat_errores_inesperados = ["rate<0.01"];
if (escenario === "fallo") {
  thresholds.groq_recuperacion = ["rate==1"];
  thresholds.groq_fallo_controlado = ["rate==1"];
}
if (escenario === "replicas") {
  thresholds.contexto_entre_replicas = ["rate==1"];
  thresholds.cupos_redis = ["max<=4"];
  thresholds.cupos_muestras = ["count>0"];
}

if (["humo", "nivel", "continuidad"].includes(escenario)) {
  thresholds.chat_admitidas = ["count>0"];
  thresholds.cupos_redis = ["max<=4"];
  thresholds.cupos_muestras = ["count>0"];
}
if (escenario === "nivel" && ipModo === "fija") thresholds.otro_visitante_admitido = ["rate==1"];
if (["humo", "continuidad"].includes(escenario)) {
  thresholds.negocio_error = ["rate<0.01"];
  if (escenario === "continuidad") {
    for (const fase of ["antes", "durante", "despues"]) {
      for (const ruta of ["carta", "disponibilidad", "reserva", "pedido", "pago_simulado"]) {
        thresholds[`negocio_ms{fase:${fase},ruta:${ruta}}`] = ["p(95)<1000"];
        thresholds[`negocio_error{fase:${fase},ruta:${ruta}}`] = ["rate<0.01"];
      }
    }
  }
}
export const options = {
  scenarios: escenarios[escenario], thresholds,
  summaryTrendStats: ["count", "avg", "p(50)", "p(95)", "p(99)", "max"],
  maxRedirects: 0,
};

function parametros(ruta, id = 1, ipPropia = false) {
  const visitante = ipModo === "fija" && !ipPropia ? 1 : id;
  return {
    headers: {
      "X-K6-Lab": marca,
      "X-K6-IP": "198.18." + Math.floor(visitante / 254) + "." + (1 + visitante % 254),
      "Content-Type": "application/json",
    },
    tags: { name: ruta },
    timeout: "5s",
    redirects: 0,
  };
}

function dato(respuesta, clave) {
  try {
    return respuesta.json(clave);
  } catch {
    return null;
  }
}

function exigir(respuesta, validacion, mensaje) {
  if (!check(respuesta, { [mensaje]: validacion })) exec.test.abort(mensaje);
}

export function setup() {
  const destinos = ["replicas", "nivel"].includes(escenario) && ipModo === "distribuida" ? api : [api[0]];
  let fecha;
  for (const url of destinos) {
    const r = http.get(url + "/__k6/ready", parametros("preflight"));
    exigir(r, (r) => r.status === 200 && dato(r, "entorno") === "k6-aislado" && dato(r, "marca") === marca,
      "Preflight del laboratorio aislado");
    fecha = dato(r, "fecha");
  }
  const modo = escenario === "fallo" ? fallo : "normal";
  exigir(http.post(sim + "/modo", JSON.stringify({ modo }), parametros("sim_modo")),
    (r) => r.status === 200 && dato(r, "modo") === modo, "Simulador HTTP aislado confirmado");
  if (escenario === "replicas" && ipModo === "distribuida") {
    const probar = (url, id, mensaje, token = null) => http.post(url + "/api/chatbot/conversacion",
      JSON.stringify({ mensaje, sede_id: 1, conversacion: token }), parametros("aislamiento_conversacion", id));
    const inicio = probar(api[0], 3001, "¿En qué horario atiende la sede?");
    const token = dato(inicio, "conversacion");
    exigir(inicio, (r) => r.status === 200 && typeof token === "string" && token.length === 43,
      "Sesión de visitante creada");
    exigir(probar(api[1], 3001, "¿Y cuándo abre?", token),
      (r) => r.status === 200 && dato(r, "conversacion") === token, "Otro proceso conserva la conversación");
    exigir(probar(api[1], 3002, "¿Y cuándo abre?", token),
      (r) => r.status === 200 && typeof dato(r, "conversacion") === "string" && dato(r, "conversacion") !== token,
      "Otro visitante recibe una conversación nueva");
  }
  return { fecha };
}

function consultar(url, id, n, acepta503 = false) {
  const r = http.post(url + "/api/chatbot/conversacion", JSON.stringify({
    mensaje: "¿Cuáles son los horarios en la sede? Consulta " + n,
    sede_id: 1, conversacion,
  }), parametros("chatbot", id));
  latencia.add(r.timings.duration);
  let valido = false;
  if (r.status === 200) {
    const nueva = dato(r, "conversacion");
    valido = typeof nueva === "string" && nueva.length === 43;
    if (escenario === "replicas" && conversacion) contextoOk.add(nueva === conversacion);
    conversacion = nueva;
    admitidas.add(1);
  } else if (r.status === 429 && dato(r, "codigo") === "CHATBOT_LIMITE") {
    limitadas.add(1);
    valido = true;
  } else if (acepta503 && r.status === 503 && dato(r, "codigo") === "CHATBOT_NO_DISPONIBLE") {
    degradadas.add(1);
    valido = true;
  }
  inesperados.add(!valido);
  return r;
}

export function chat() {
  const n = exec.vu.iterationInScenario;
  const usarDos = escenario === "replicas" || (escenario === "nivel" && ipModo === "distribuida");
  consultar(api[usarDos ? (exec.vu.idInTest + n) % 2 : 0], exec.vu.idInTest, n);
  if (escenario === "replicas") sleep(14);
  if (["saturacion", "aislamiento", "nivel", "continuidad", "humo"].includes(escenario)) sleep(1);
}

export function otroVisitante() {
  const r = http.post(api[0] + "/api/chatbot/conversacion", JSON.stringify({
    mensaje: "¿A qué hora abre la sede?", sede_id: 1, conversacion: null,
  }), parametros("visitante_independiente", 4000, true));
  saludOtro.add(r.status === 200);
}

export function negocio(datos) {
  const fase = exec.scenario.name;
  const medir = (ruta, r, valido) => {
    const tags = { fase, ruta };
    rendimientoNegocio.add(r.timings.duration, tags);
    erroresNegocio.add(!valido, tags);
    if (!valido) {
      console.warn(JSON.stringify({ fase, ruta, status: r.status,
        codigo: dato(r, "codigo"), campos: Object.keys(dato(r, "detalles") || {}) }));
    }
    return valido;
  };
  const url = api[0];
  const carta = http.get(url + "/api/categorias?sede_id=1", parametros("carta"));
  const cartaOk = medir("carta", carta, carta.status === 200);
  const disp = http.get(url + "/api/reservas/disponibilidad?sede_id=1&fecha=" + datos.fecha
    + "&hora=19:00&tipo_ocasion=familiar&num_personas=4", parametros("disponibilidad"));
  const dispOk = medir("disponibilidad", disp, disp.status === 200);
  const horas = ["16:00", "19:00", "21:00"];
  const r = http.post(url + "/api/reservas", JSON.stringify({
    sede_id: 1, fecha: datos.fecha, hora: horas[exec.scenario.iterationInTest % horas.length],
    tipo_ocasion: "familiar", num_personas: 4,
    cliente_nombre: "Visitante de laboratorio", cliente_contacto: "900001001",
  }), parametros("crear_reserva_aislada"));
  latenciaTx.add(r.timings.duration);
  const reservaOk = medir("reserva", r, r.status === 201 && !!dato(r, "codigo_confirmacion"));
  if (reservaOk) transacciones.add(1);
  const pedido = http.post(url + "/api/takeaway", JSON.stringify({
    cliente_nombre: "Visitante de laboratorio", cliente_contacto: "900001001",
    items: [{ platillo_id: 1, cantidad: 1 }],
  }), parametros("pedido_aislado"));
  const pedidoOk = medir("pedido", pedido, pedido.status === 201 && !!dato(pedido, "token_seguimiento"));
  let pagoOk = false;
  if (pedidoOk) {
    const p = parametros("pago_simulado");
    p.headers["X-Seguimiento-Token"] = dato(pedido, "token_seguimiento");
    const pago = http.post(url + "/api/pedidos/" + dato(pedido, "id") + "/pagos", JSON.stringify({
      metodo: "YAPE", monto: dato(pedido, "total"),
      token_pago: { token: "e2e-pendiente", payment_method_id: "yape", installments: 1 },
    }), p);
    pagoOk = medir("pago_simulado", pago, pago.status === 201 && dato(pago, "estado") === "PENDIENTE");
  } else {
    erroresNegocio.add(true, { fase, ruta: "pago_simulado" });
  }
  continuidadErrores.add(!(cartaOk && dispOk && reservaOk && pedidoOk && pagoOk));
}

function registrarInfraestructura(destinos) {
  for (const destino of destinos) {
    const r = http.get(destino + "/__k6/ready", parametros("cupos_redis"));
    if (r.status === 200 && dato(r, "marca") === marca) {
      cupos.add(dato(r, "ocupados"));
      muestras.add(1);
      const replica = { replica: String(dato(r, "replica")) };
      cpu.add(dato(r, "cpu_s"), replica);
      redisOps.add(dato(r, "redis.ops_s"));
      redisMem.add(dato(r, "redis.memoria"));
      redisRechazos.add(dato(r, "redis.rechazos"));
      sqliteConsultas.add(dato(r, "sqlite.cantidad"), replica);
      sqliteMs.add(dato(r, "sqlite.ms"), replica);
    }
  }
  const r = http.get(sim + "/stats", parametros("groq_activas"));
  if (r.status === 200) {
    groqActivas.add(dato(r, "activas"));
    llamadasIA.add(dato(r, "llamadas"));
    picoIA.add(dato(r, "pico"));
  }
}

export function muestra() {
  registrarInfraestructura(["replicas", "nivel"].includes(escenario) && ipModo === "distribuida" ? api : [api[0]]);
  sleep(1);
}

export function probarFallo() {
  registrarInfraestructura([api[0]]);
  const previo = dato(http.get(sim + "/stats", parametros("sim_stats")), "llamadas");
  for (let i = 0; i < 4; i++) {
    const r = consultar(api[0], i + 1, i, true);
    const esperado = fallo === "429" ? 429 : ["lento", "segunda_invalida"].includes(fallo) ? 200 : 503;
    const hechosConservados = fallo !== "segunda_invalida"
      || (typeof dato(r, "mensaje") === "string" && dato(r, "mensaje").includes("Sede laboratorio"));
    contratoFallo.add(r.status === esperado && hechosConservados);
    sleep(2);
  }
  if (["timeout", "500", "503"].includes(fallo)) {
    const actual = dato(http.get(sim + "/stats", parametros("sim_stats")), "llamadas");
    contratoFallo.add(Number.isInteger(previo) && Number.isInteger(actual) && actual - previo === 3);
  }
  registrarInfraestructura([api[0]]);
  exigir(http.post(sim + "/modo", JSON.stringify({ modo: "normal" }), parametros("sim_modo")),
    (r) => r.status === 200 && dato(r, "modo") === "normal", "Simulador recuperado");
  sleep(23);
  let recuperado = false;
  for (let i = 0; i < 4 && !recuperado; i++) {
    recuperado = consultar(api[0], 10 + i, 10 + i, true).status === 200;
    if (!recuperado) sleep(5);
  }
  recuperacion.add(recuperado);
  registrarInfraestructura([api[0]]);
}


export function handleSummary(data) {
  const destino = __ENV.RAIZ_K6_RESUMEN;
  const resumen = JSON.stringify(data, null, 2);
  return destino ? { [destino]: resumen, stdout: resumen } : { stdout: resumen };
}
