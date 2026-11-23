import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";

const tokens = [
  ["Espresso", "bg-brand-ink"], ["Terracota", "bg-brand-accent"], ["Madera", "bg-brand-wood"],
  ["Dorado", "bg-brand-gold"], ["Borde", "bg-brand-line border border-brand-field"],
];
const escala = [
  ["Título de página", "Bricolage Grotesque", "30 px / 700 / 1.2", "text-3xl font-bold tracking-[-0.01em] text-brand-ink"],
  ["Título de tarjeta", "Bricolage Grotesque", "20 px / 700 / 1.3", "text-xl font-bold tracking-[-0.01em] text-brand-ink"],
  ["Texto base", "DM Sans", "16 px / 400 / 1.6", "text-base text-brand-ink"],
  ["Texto secundario", "DM Sans", "14 px / 400 / 1.55", "text-sm text-brand-muted"],
  ["Etiqueta", "DM Sans", "13 px / 600 / 1.4", "text-[13px] font-semibold text-brand-muted"],
  ["Monto / KPI", "DM Sans", "30 px / 700 / 1.2", "text-3xl font-bold tabular-nums text-brand-ink"],
  ["Encabezado de tabla", "DM Sans", "13 px / 600 / 1.4", "text-[13px] font-semibold tracking-[0.04em] text-brand-muted"],
];

export default function DevStylesPage() {
  return <main className="page-container space-y-8 py-10" data-pantalla="guia-estilos">
    <header><h1 className="section-title text-3xl font-bold text-brand-ink">Guía de estilos</h1><p className="mt-2 text-sm text-brand-muted">Solo disponible durante desarrollo.</p></header>
    <section aria-labelledby="tokens"><h2 id="tokens" className="mb-3 text-xl font-bold text-brand-ink">Tokens</h2><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">{tokens.map(([nombre, clase]) => <div key={nombre} className="rounded-xl border border-brand-line bg-brand-surface p-3"><div className={`h-12 rounded-lg ${clase}`} /><p className="mt-2 text-sm font-semibold text-brand-ink">{nombre}</p></div>)}</div></section>
    <section aria-labelledby="tipografia"><h2 id="tipografia" className="mb-3 text-xl font-bold text-brand-ink">Escala tipográfica</h2><Card><CardContent className="grid items-start gap-4 sm:grid-cols-2">{escala.map(([nombre, fuente, detalle, clase]) => <div key={nombre} className="space-y-1"><p className={clase}>{nombre === "Monto / KPI" ? "S/ 18,392.00" : nombre}</p><p className="text-sm text-brand-muted">{fuente}. {detalle}</p></div>)}</CardContent></Card></section>
    <section aria-labelledby="componentes"><h2 id="componentes" className="mb-3 text-xl font-bold text-brand-ink">Componentes</h2><Card><CardHeader><CardTitle>Controles</CardTitle></CardHeader><CardContent className="grid items-start gap-4 sm:grid-cols-2"><div className="flex flex-wrap items-start gap-3"><Button>Primario</Button><Button variant="outline">Secundario</Button><Button variant="ghost">Texto</Button></div><div className="space-y-3"><Input aria-label="Ejemplo de texto" placeholder="Campo de ejemplo" /><Select aria-label="Ejemplo de selección"><option>Selecciona una opción</option></Select></div><div className="flex flex-wrap items-start gap-2"><Badge>NUEVO</Badge><Badge variant="warning">MÁS VENDIDO</Badge><Badge variant="danger">PICANTE</Badge></div></CardContent></Card></section>
    <section aria-labelledby="ejemplos"><h2 id="ejemplos" className="mb-3 text-xl font-bold text-brand-ink">Tarjetas</h2><div className="grid gap-4 md:grid-cols-2"><Card className="border-t-[3px] border-t-brand-gold"><CardContent className="p-4"><p className="text-sm text-brand-muted">Ventas netas</p><p className="mt-1 text-3xl font-bold tabular-nums text-brand-brick">S/ 18,392.00</p></CardContent></Card><Card><CardContent className="space-y-2 p-4"><h3 className="section-title text-lg font-bold">Producto de la carta</h3><p className="text-sm text-brand-muted">Borde suave, sombra cálida y radio de 12 px.</p><p className="font-bold text-brand-accent">S/ 24.00</p></CardContent></Card></div></section>
    <section aria-labelledby="inventario"><h2 id="inventario" className="mb-3 text-xl font-bold text-brand-ink">Inventario de controles</h2><Card><CardContent className="grid items-start gap-3 text-sm text-brand-muted sm:grid-cols-2"><p><strong className="text-brand-ink">Componentes:</strong> 149 Button, 52 Input y 17 Select.</p><p><strong className="text-brand-ink">Controles nativos:</strong> 21 button, 11 input y 5 select.</p></CardContent></Card></section>
  </main>;
}
