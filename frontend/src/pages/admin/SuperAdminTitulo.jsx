export function SuperAdminTitulo({ titulo, descripcion, icono: Icono, acciones }) {
  return (
    <header className="super-admin-titulo">
      <div className="super-admin-titulo-texto">
        <span className="super-admin-emblema" aria-hidden="true"><Icono /></span>
        <div className="min-w-0">
          <h2>{titulo}</h2>
          {descripcion && <p>{descripcion}</p>}
        </div>
      </div>
      {acciones && <div className="super-admin-titulo-acciones">{acciones}</div>}
    </header>
  );
}
