import { Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { PlatilloSinFoto } from "@/components/carta/PlatilloSinFoto";

export function CarritoItem({ item, onUpdate, onRemove }) {
  return (
    <div className="takeaway-item">
      <div className="takeaway-miniatura">
        <ImagenProducto url={item.imagen_url} alt="" ancho={128} proporcion={null} forzarCover fallback={<PlatilloSinFoto compacto />} />
      </div>
      <div className="takeaway-item-datos">
        <p className="font-bold text-brand-brick">{item.nombre}</p>
        <p className="text-sm text-brand-orange">{formatearPrecio(item.precio)}</p>
        <div className="takeaway-cantidad">
        <Button
          variant="outline"
          size="icon"
          aria-label={`Reducir cantidad de ${item.nombre}`}
          onClick={() => onUpdate(item.platillo_id, item.cantidad - 1)}
        >
          <Minus aria-hidden="true" />
        </Button>
        <span>{item.cantidad}</span>
        <Button
          variant="outline"
          size="icon"
          aria-label={`Aumentar cantidad de ${item.nombre}`}
          onClick={() => onUpdate(item.platillo_id, item.cantidad + 1)}
        >
          <Plus aria-hidden="true" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          className="text-brand-error"
          aria-label={`Quitar ${item.nombre} del pedido`}
          onClick={() => onRemove(item.platillo_id)}
        >
          <Trash2 aria-hidden="true" />
        </Button>
        </div>
      </div>
    </div>
  );
}

export function ResumenCarrito({ items, total, cantidad, children, renderItem }) {
  return (
    <Card className="takeaway-resumen">
      <CardContent className="takeaway-resumen-contenido">
        <h2 className="takeaway-resumen-titulo"><ShoppingBag aria-hidden="true" /> Tu pedido ({cantidad})</h2>
        {items.length === 0 ? (
          <p className="text-brand-muted text-sm text-center py-8">
            Agrega platillos desde la carta
          </p>
        ) : (
          <>
            <div className="takeaway-items divide-y divide-brand-line">
              {renderItem
                ? items.map(renderItem)
                : items.map((item) => (
                    <div key={item.platillo_id} className="flex justify-between py-2 text-sm">
                      <span>{item.cantidad}x {item.nombre}</span>
                      <span className="font-medium">{formatearPrecio(item.precio * item.cantidad)}</span>
                    </div>
                  ))}
            </div>
            <div className="takeaway-total">
              <span>Total a pagar</span>
              <strong>{formatearPrecio(total)}</strong>
            </div>
          </>
        )}
        {children && <div className="takeaway-pie-pedido">{children}</div>}
      </CardContent>
    </Card>
  );
}
