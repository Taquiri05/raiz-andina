import { spawnSync } from "node:child_process";

// Solo los avisos transitivos de Jest documentados en la evidencia 2.4.
const excepcionesDesarrollo = new Set(["GHSA-3g3m-2fjr-6pw4", "GHSA-g3hv-75wg-m249"]);

const resultado = spawnSync(process.execPath, [process.env.npm_execpath, "audit", "--json"], {
  encoding: "utf8",
});

let informe;
try {
  informe = JSON.parse(resultado.stdout);
} catch {
  console.error("npm audit no devolvió un informe legible.");
  process.exit(1);
}

if (resultado.error || informe.error || !informe.metadata || ![0, 1].includes(resultado.status)) {
  console.error("Falló la consulta de auditoría npm.");
  process.exit(1);
}

const vulnerabilidades = Object.values(informe.vulnerabilities);
if (vulnerabilidades.length === 0 && resultado.status === 0) {
  console.log("npm audit completo sin avisos.");
  process.exit(0);
}

const avisos = vulnerabilidades.flatMap(({ via }) => via.filter((aviso) => typeof aviso === "object"));
const ids = avisos.map(({ url }) => url?.split("/").at(-1));
console.log(JSON.stringify({
  resumen: informe.metadata.vulnerabilities,
  avisos: ids,
}));

if (
  resultado.status !== 1 ||
  !ids.length ||
  vulnerabilidades.some(({ severity }) => severity !== "moderate") ||
  ids.some((id) => !excepcionesDesarrollo.has(id))
) {
  process.exit(1);
}

console.log("Solo se detectaron los avisos de desarrollo documentados para Jest.");
