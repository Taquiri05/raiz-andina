/**
 * Cuentas creadas por backend/seed.py — mismos emails y contraseñas, para
 * no duplicar (ni divergir de) la fuente de verdad. Si seed.py cambia estos
 * valores, hay que actualizarlos acá también.
 */
export const CUENTAS_SEMILLA = {
  SUPER_ADMIN: {
    email: "superadmin@raizandina.pe",
    password: "SuperAdmin123!",
    rol: "SUPER_ADMIN",
  },
  ADMIN_SEDE_1: {
    email: "admin.sede1@raizandina.pe",
    password: "AdminSede123!",
    rol: "ADMIN_SEDE",
    sedeId: 1,
  },
  ADMIN_SEDE_2: {
    email: "admin.sede2@raizandina.pe",
    password: "AdminSede123!",
    rol: "ADMIN_SEDE",
    sedeId: 2,
  },
  ADMIN_SEDE_3: {
    email: "admin.sede3@raizandina.pe",
    password: "AdminSede123!",
    rol: "ADMIN_SEDE",
    sedeId: 3,
  },
  COCINA_1: {
    email: "cocina.sede1@raizandina.pe",
    password: "Cocina123!",
    rol: "COCINA",
    sedeId: 1,
  },
  COCINA_2: {
    email: "cocina.sede2@raizandina.pe",
    password: "Cocina123!",
    rol: "COCINA",
    sedeId: 2,
  },
  COCINA_3: {
    email: "cocina.sede3@raizandina.pe",
    password: "Cocina123!",
    rol: "COCINA",
    sedeId: 3,
  },
  MOZO_1: {
    email: "mozo.sede1@raizandina.pe",
    password: "Mozo123!",
    rol: "MOZO",
    sedeId: 1,
  },
  MOZO_2: {
    email: "mozo.sede2@raizandina.pe",
    password: "Mozo123!",
    rol: "MOZO",
    sedeId: 2,
  },
};
