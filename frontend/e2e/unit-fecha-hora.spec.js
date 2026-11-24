// =============================================================================
// e2e/unit-fecha-hora.spec.js
// Pruebas unitarias del helper único de horas (src/utils/fechaHora.js): formato de 12 horas en America/Lima.
// El proyecto no tiene Vitest/Jest, así que corren en el propio ejecutor de Playwright (sin navegador).
// =============================================================================
import { test, expect } from "@playwright/test";
import {
  formatearFechaHora12,
  formatearFechaHora12ConSegundos,
  formatearFechaLima,
  formatearHora12,
  formatearHorario12,
} from "../src/utils/fechaHora.js";

test.describe("Helper de horas en 12 h (hora de Lima)", () => {
  const casos = [
    ["00:00", "12:00 a. m."],
    ["00:30", "12:30 a. m."],
    ["01:05", "1:05 a. m."],
    ["11:59", "11:59 a. m."],
    ["12:00", "12:00 p. m."],
    ["13:05", "1:05 p. m."],
    ["21:05", "9:05 p. m."],
    ["23:59", "11:59 p. m."],
    ["21:05:33", "9:05 p. m."],
  ];
  for (const [entrada, esperado] of casos) {
    test(`hora ${entrada} -> ${esperado}`, () => {
      expect(formatearHora12(entrada)).toBe(esperado);
    });
  }

  test("una fecha-hora sin zona se toma como hora de pared de Lima (sin conversión)", () => {
    expect(formatearHora12("2026-11-09T21:05:00")).toBe("9:05 p. m.");
    expect(formatearFechaHora12("2026-11-09T21:05:00")).toBe("09/11/2026, 9:05 p. m.");
    expect(formatearFechaHora12("2026-11-09 00:00:00")).toBe("09/11/2026, 12:00 a. m.");
  });

  test("un instante UTC o con desfase se muestra en hora de Lima", () => {
    expect(formatearHora12("2026-11-10T02:05:00Z")).toBe("9:05 p. m.");
    expect(formatearFechaHora12("2026-11-10T02:05:00Z")).toBe("09/11/2026, 9:05 p. m.");
    expect(formatearFechaHora12("2026-11-09T22:05:00-04:00")).toBe("09/11/2026, 9:05 p. m.");
    expect(formatearFechaHora12("2026-11-09T21:05:00-05:00")).toBe("09/11/2026, 9:05 p. m.");
  });

  test("la zona de la PC no cambia el resultado", () => {
    const original = process.env.TZ;
    try {
      process.env.TZ = "Asia/Tokyo";
      expect(formatearFechaHora12("2026-11-10T02:05:00Z")).toBe("09/11/2026, 9:05 p. m.");
      expect(formatearFechaHora12("2026-11-09T21:05:00")).toBe("09/11/2026, 9:05 p. m.");
    } finally {
      if (original === undefined) delete process.env.TZ;
      else process.env.TZ = original;
    }
  });

  test("con segundos, solo fecha y horario", () => {
    expect(formatearFechaHora12ConSegundos("2026-11-09T21:05:33")).toBe("09/11/2026, 9:05:33 p. m.");
    expect(formatearFechaLima("2026-11-10T02:05:00Z")).toBe("09/11/2026");
    expect(formatearHorario12("11:00", "22:00")).toBe("11:00 a. m. – 10:00 p. m.");
  });

  test("valores vacíos o inválidos dan texto vacío", () => {
    for (const v of [null, undefined, "", "no es hora", "2026-13"]) {
      expect(formatearHora12(v)).toBe("");
      expect(formatearFechaHora12(v)).toBe("");
    }
  });
});
