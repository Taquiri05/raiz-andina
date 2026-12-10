from decimal import Decimal

import pytest

from app.modules.chatbot.application.service import Conversar
from app.modules.chatbot.domain.recomendaciones import combinar_opciones


def plato(id_, nombre, categoria, coste, descripcion="", disponible=True):
    return {"id":id_, "nombre":nombre, "categoria":categoria,"precio":coste,
            "descripcion":descripcion,"disponible":disponible,"imagen_url":"https://res.cloudinary.com/demo/plato.jpg"}


class Carta:
    def __init__(self):
        self.carta = [
            plato(1,"Lomo saltado","Fondos",20,"Con carne de res"),
            plato(2,"Pollo al jugo","Fondos",16,"Preparación con pollo"),
            plato(3,"Chicha morada","Refrescos de casa",4),
            plato(4,"Mazamorra","Dulces de estación",5),
            plato(5,"Papa a la huancaína","Entradas",6),
            plato(6,"Bebida artesanal","Refrescos de casa",6),
            plato(7,"Carne especial","Fondos",1,"Con carne de res",False),
            plato(8,"Puca picante","Cocina regional",18,"Plato típico ayacuchano"),
        ]

    def sedes(self):
        return [{"id":1,"nombre":"Central"},{"id":2,"nombre":"Feria"}]

    def productos(self,sede):
        return self.carta if sede==1 else [plato(20,"Especial de Feria","Fondos",12)]

    def categorias(self,sede):
        return [{"nombre":n} for n in dict.fromkeys(p["categoria"] for p in self.productos(sede))]

    def mas_vendido(self,sede):
        return self.productos(sede)[0]


class Modelo:
    def __init__(self,*acciones,redaccion=None):
        self.acciones = iter(acciones)
        self.redaccion = redaccion
        self.contextos = []

    def decidir(self,mensaje,contexto):
        self.contextos.append(contexto)
        return next(self.acciones)

    def redactar(self,hechos):
        if self.redaccion:
            return self.redaccion(hechos)


def recomendacion(**k):
    return "recomendar_por_presupuesto",k


def validar(opciones,presupuesto,personas):
    assert 1<=len(opciones)<=3
    assert len({tuple((p["id"],p["cantidad"]) for p in a["productos"]) for a in opciones})==len(opciones)
    for a in opciones:
        assert a["personas"]==personas
        assert all(p["disponible"] and p["cantidad"]>=1 and p["id"]!=7 for p in a["productos"])
        assert all(Decimal(str(p["precio"]))*p["cantidad"]==Decimal(p["subtotal"]) for p in a["productos"])
        total=sum(Decimal(p["subtotal"]) for p in a["productos"])
        assert total==Decimal(a["total"])<=presupuesto
        assert Decimal(a["restante"])==presupuesto-total


@pytest.mark.parametrize("importe",[5,10,20,50,100])
def test_presupuestos_priorizan_comida_cuando_es_posible(importe):
    bot=Conversar(Carta(),Modelo(recomendacion(presupuesto=importe)))
    r,_=bot.ejecutar(f"Tengo {importe} soles, ¿qué recomiendas?",1,{})
    validar(r["alternativas"],importe,1)
    assert "una persona" in r["mensaje"]
    if importe>=20:
        assert any(p["categoria"]=="Fondos" for p in r["alternativas"][0]["productos"])
    if importe>=50:
        assert len(r["alternativas"])==3
        assert len({p["categoria"] for p in r["alternativas"][0]["productos"]})>=3
        assert Decimal(r["alternativas"][0]["restante"])>0
    assert r["total"]==r["alternativas"][0]["total"]


def test_grupo_y_componentes_dinamicos_sin_exceder_presupuesto():
    modelo=Modelo(recomendacion(presupuesto=80,personas=3,categorias=["Fondos","Refrescos de casa"]))
    r,_=Conversar(Carta(),modelo).ejecutar("Somos tres personas con 80 soles y queremos plato principal y bebida",1,{})
    validar(r["alternativas"],80,3)
    for a in r["alternativas"]:
        for c in ("Fondos","Refrescos de casa"):
            assert sum(p["cantidad"] for p in a["productos"] if p["categoria"]==c)==3


def test_categorias_nuevas_cambios_en_carta_y_economico():
    carta=Carta()
    carta.carta.extend([plato(10,"Trufa nueva","Cacao del valle",7),plato(11,"Cacao frío","Cacao del valle",8)])
    modelo=Modelo(("consultar_categorias",{}),
                  recomendacion(categorias=["Cacao del valle"],economico=True),
                  recomendacion(categorias=["Cacao del valle"],economico=True))
    bot=Conversar(carta,modelo)
    assert "Cacao del valle" in bot.ejecutar("¿Qué categorías tienen?",1,{})[0]["mensaje"]
    r,_=bot.ejecutar("¿Cuál es el más barato de Cacao del valle?",1,{})
    assert r["productos"][0]["id"]==10 and r["total"]=="7.00"
    carta.carta[-2]["disponible"]=False
    carta.carta[-1].update(precio=9,descripcion="Con cacao de temporada",imagen_url="https://res.cloudinary.com/demo/nueva.jpg")
    r,_=bot.ejecutar("¿Cuál es el más barato de Cacao del valle?",1,{})
    assert r["productos"][0]["id"]==11 and r["total"]=="9.00"
    assert r["productos"][0]["descripcion"]=="Con cacao de temporada"
    assert r["productos"][0]["imagen"].endswith("nueva.jpg")


def test_categoria_exclusiva_productos_y_exclusiones():
    carta=Carta()
    opciones=combinar_opciones(carta.productos(1),Decimal(20),1,categorias=["Dulces de estación"])
    validar(opciones,20,1)
    assert [[p["id"] for p in a["productos"]] for a in opciones]==[[4]]
    opciones=combinar_opciones(carta.productos(1),Decimal(50),1,
                               categorias=["postre"],productos=["Pollo al jugo"],excluir=["bebidas"])
    validar(opciones,50,1)
    assert [[p["id"] for p in a["productos"]] for a in opciones]==[[2,4]]
    assert not combinar_opciones(carta.productos(1),Decimal(2),3,preferencia="pollo")


def test_seguimiento_conserva_presupuesto_ajusta_ingrediente_y_reinicia_en_otro_tema():
    modelo=Modelo(recomendacion(presupuesto=50),recomendacion(preferencia="carne"),
                  recomendacion(categorias=["Refrescos de casa"],agregar=True),
                  recomendacion(),recomendacion(excluir=["bebidas"]),
                  ("consultar_sedes",{}),recomendacion(categorias=["Dulces de estación"],continuar=False))
    bot=Conversar(Carta(),modelo)
    contexto={}
    preguntas=["Tengo 50 soles","Quiero carne","Agrega una bebida","Mejor algo más barato","No quiero bebidas",
               "¿Cuáles son los horarios?","¿Qué postres recomiendas?"]
    resultados=[]
    for q in preguntas:
        r,contexto=bot.ejecutar(q,1,contexto)
        resultados.append(r)
    for r in resultados[1:5]:
        assert any(p["id"]==1 for p in r["productos"])
        validar(r["alternativas"],50,1)
    assert {p["categoria"] for p in resultados[2]["productos"]}=={"Fondos","Refrescos de casa"}
    assert Decimal(resultados[3]["total"]) < Decimal(resultados[2]["total"])
    assert all(p["categoria"]!="Refrescos de casa" for p in resultados[4]["productos"])
    assert "presupuesto" not in modelo.contextos[-2]
    assert resultados[-1]["alternativas"][0]["restante"] is None


def test_mas_vendido_no_inventa_ranking_por_categoria():
    modelo=Modelo(("consultar_mas_vendido",{"categoria":"Entradas"}),
                  ("consultar_mas_vendido",{"categoria":"Fondos"}))
    bot=Conversar(Carta(),modelo)
    r,_=bot.ejecutar("¿Cuál es la entrada más vendida?",1,{})
    assert "no publica un ranking" in r["mensaje"] and r["productos"]==[]
    r,_=bot.ejecutar("¿Cuál es el más vendido de Fondos?",1,{})
    assert "distintivo" in r["mensaje"] and r["productos"][0]["id"]==1


def test_ofrece_alternativa_individual_y_rechaza_presupuesto_imposible():
    bot=Conversar(Carta(),Modelo(recomendacion(categorias=["Fondos"]),recomendacion()))
    r,_=bot.ejecutar("Tengo 20 soles para tres personas",1,{})
    validar(r["alternativas"],20,1)
    assert "3 personas" in r["mensaje"] and "una persona" in r["mensaje"]
    r,_=bot.ejecutar("Tengo 2 soles",1,{})
    assert "No encontré" in r["mensaje"] and not r.get("alternativas")


def test_groq_puede_priorizar_pero_no_inventar_opciones():
    llamadas=[]
    def elegir(hechos):
        opciones=hechos["opciones_verificadas"]
        llamadas.append(opciones[0]["total"])
        if len(llamadas)==1:
            assert len(opciones)==3
            return "priorizar_recomendacion",{"indice":2}
        return "Con gusto. [[hechos]]"
    bot=Conversar(Carta(),Modelo(recomendacion(presupuesto=50),redaccion=elegir))
    r,ctx=bot.ejecutar("Tengo 50 soles",1,{})
    validar(r["alternativas"],50,1)
    assert r["total"]==ctx["ultimo_total"]==llamadas[1] and llamadas[0]!=llamadas[1]
    assert r["mensaje"].startswith("Con gusto.")


def test_otra_opcion_y_sede_respetan_catalogo_actual():
    bot=Conversar(Carta(),Modelo(recomendacion(),recomendacion(variar=True),recomendacion()))
    r,ctx=bot.ejecutar("Tengo 50 soles",1,{})
    otra,_=bot.ejecutar("Recomiéndame algo diferente",1,ctx)
    assert {p["id"] for p in otra["productos"]}!={p["id"] for p in r["productos"]}
    feria,_=bot.ejecutar("¿Qué tienen en carta?",2,ctx)
    assert [p["id"] for p in feria["productos"]]==[20]


def test_preferencia_por_principal_y_postre_no_duplica_las_categorias():
    bot=Conversar(Carta(),Modelo(recomendacion(preferencia="carne",categorias=["postre"])))
    r,_=bot.ejecutar("Tengo 50 soles, quiero comer carne y también un postre",1,{})
    validar(r["alternativas"],50,1)
    assert {p["id"] for p in r["productos"]}=={1,4}
    opciones=combinar_opciones(Carta().productos(1),Decimal(20),1,categorias=["bebidas","Refrescos de casa"])
    assert all(sum(p["cantidad"] for p in a["productos"])==1 for a in opciones)


@pytest.mark.parametrize("monto",["0","-5"])
def test_presupuesto_no_positivo_no_se_interpreta_como_sin_tope(monto):
    r,_=Conversar(Carta(),Modelo(recomendacion())).ejecutar(f"Tengo {monto} soles",1,{})
    assert not r.get("alternativas") and "mayor a cero" in r["mensaje"]


def test_producto_agotado_ofrece_sustituciones_sin_recomendarlo():
    bot=Conversar(Carta(),Modelo(recomendacion(platos=["Carne especial"],excluir=["Pollo al jugo"])))
    r,_=bot.ejecutar("Tengo 50 soles, quiero Carne especial, sin pollo",1,{})
    validar(r["alternativas"],50,1)
    assert "No encontré una combinación con los productos solicitados" in r["mensaje"]
    assert [p["id"] for p in r["productos"]]==[1]
