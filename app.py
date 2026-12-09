"""
Pedidos Mayoristas - Frigorífico Traslasierra
Circuito: Vendedor carga -> Preparación confirma stock -> Despacho marca "salió" -> Chofer marca "entregado".
Sin precios. Cada usuario ve solo lo que le corresponde.
"""
import os
import html
import hashlib
import secrets
from datetime import datetime, date, timedelta
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import create_engine, text

TZ = ZoneInfo("America/Argentina/Buenos_Aires")

st.set_page_config(page_title="Pedidos Traslasierra", page_icon="📦", layout="centered",
                   initial_sidebar_state="collapsed")

VEHICULOS_INICIALES = ["Ford Transit", "Iveco", "Fiat Fiorino 2026", "Fiat Fiorino 2022", "Fiat Fiorino 2011"]

ROLES = {
    "vendedor": "Vendedor",
    "preparacion": "Preparación de pedidos",
    "despacho": "Despacho",
    "chofer": "Chofer",
    "admin": "Administrador",
}

ESTADOS = {
    "pendiente": "Esperando stock",
    "faltantes": "Con faltantes",
    "confirmado": "Por preparar",
    "preparado": "Preparado",
    "despachado": "En viaje",
    "entregado": "Entregado",
    "cancelado": "Cancelado",
}

STOCK = {"pendiente": "", "ok": "Hay", "parcial": "Parcial", "sin_stock": "No hay"}

# Avance del pedido: cuántas etapas están cumplidas
ETAPAS = ["Cargado", "Stock", "Preparado", "Salió", "Entregado"]
AVANCE = {"pendiente": 1, "faltantes": 1, "confirmado": 2, "preparado": 3, "despachado": 4, "entregado": 5}
DIAS_LARGO = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_LARGO = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
               "octubre", "noviembre", "diciembre"]

DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

CSS = """
<style>
:root {
  --carmin: #A4161A; --carmin-osc: #7E1013; --tinta: #1E2A32; --acero: #5B6F7B;
  --escarcha: #EEF2F4; --linea: #D3DCE1; --blanco: #FFFFFF;
  --amarillo: #A86A00; --naranja: #C2410C; --azul: #1D5D8C; --violeta: #4F3E8F; --verde: #2F7D4F;
}
.block-container { padding-top: 1.2rem; padding-bottom: 4rem; max-width: 760px; }
header[data-testid="stHeader"] { background: transparent; height: 0; }
[data-testid="stSidebarCollapsedControl"], #MainMenu, footer { display: none; }
h1, h2, h3 { letter-spacing: -0.01em; }

/* Barra superior */
.barra { display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem;
  border-bottom: 3px solid var(--carmin); padding-bottom: .55rem; margin-bottom: .2rem; }
.marca { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.9rem;
  line-height: 1; color: var(--tinta); }
.marca small { display: block; font-family: 'Barlow', sans-serif; font-weight: 500; font-size: .85rem;
  color: var(--acero); letter-spacing: 0; margin-top: .15rem; }
.quien { text-align: right; font-size: .9rem; color: var(--acero); line-height: 1.2; }
.quien b { color: var(--tinta); font-weight: 600; }

/* Acceso */
.acceso { margin: 8vh 0 1.5rem; }
.acceso .marca { font-size: 3.4rem; }
.acceso .marca small { font-size: 1.05rem; }
.acceso .raya { width: 3.5rem; height: 5px; background: var(--carmin); margin-top: .8rem; border-radius: 3px; }

/* Tarjeta de pedido */
.pedido { background: var(--blanco); border: 1px solid var(--linea); border-left: 6px solid var(--acero);
  border-radius: 10px; padding: .85rem 1rem .9rem; margin-bottom: .6rem; }
.pedido.pendiente { border-left-color: var(--amarillo); }
.pedido.faltantes { border-left-color: var(--naranja); }
.pedido.confirmado { border-left-color: var(--azul); }
.pedido.preparado { border-left-color: #0F766E; }
.pedido.despachado { border-left-color: var(--violeta); }
.pedido.entregado { border-left-color: var(--verde); }
.pedido.cancelado { border-left-color: var(--linea); opacity: .75; }
.pedido-top { display: flex; justify-content: space-between; align-items: center; gap: .5rem; }
.nro { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.05rem; color: var(--acero); }
.cliente { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.6rem;
  line-height: 1.1; color: var(--tinta); margin: .1rem 0 .25rem; }
.meta { display: flex; flex-wrap: wrap; gap: .25rem 1.1rem; font-size: .92rem; color: var(--acero); }
.meta b { color: var(--tinta); font-weight: 600; }
.obs { margin-top: .5rem; font-size: .92rem; color: var(--tinta); background: var(--escarcha);
  border-radius: 6px; padding: .4rem .6rem; }

/* Estados */
.chip { display: inline-block; font-size: .8rem; font-weight: 600; padding: .18rem .6rem; border-radius: 999px;
  white-space: nowrap; background: var(--escarcha); color: var(--acero); }
.chip.pendiente { background: #FBF0DA; color: var(--amarillo); }
.chip.faltantes { background: #FDE7DC; color: var(--naranja); }
.chip.confirmado { background: #DEEBF5; color: var(--azul); }
.chip.preparado { background: #D5EFEC; color: #0F766E; }
.chip.despachado { background: #E8E4F5; color: var(--violeta); }
.chip.entregado { background: #DFF0E5; color: var(--verde); }
.chip.ok { background: #DFF0E5; color: var(--verde); }
.chip.parcial { background: #FDE7DC; color: var(--naranja); }
.chip.sin_stock { background: #F8DADB; color: var(--carmin); }

/* Avance */
.track { display: grid; grid-template-columns: repeat(5, 1fr); gap: 4px; margin-top: .8rem; }
.paso { font-size: .75rem; color: var(--acero); padding-top: 6px; border-top: 4px solid var(--linea); }
.paso.hecho { border-top-color: var(--tinta); color: var(--tinta); }
.paso.actual { border-top-color: var(--carmin); color: var(--carmin); font-weight: 600; }
.paso.alerta { border-top-color: var(--naranja); color: var(--naranja); font-weight: 600; }

/* Pedido visto por el vendedor: semáforo */
.pedido-v { background: var(--blanco); border: 1px solid var(--linea); border-radius: 10px;
  padding: .8rem 1rem .9rem; margin-bottom: .6rem; }
.luces { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .45rem; margin-top: .6rem; }
.luz { border-radius: 8px; padding: .45rem .55rem; background: var(--escarcha); line-height: 1.2; }
.luz span { display: block; font-size: .78rem; color: var(--acero); }
.luz b { display: block; font-size: 1rem; }
.luz small { display: block; font-size: .78rem; margin-top: .1rem; }
.luz.si { background: #DFF0E5; } .luz.si b, .luz.si small { color: var(--verde); }
.luz.medio { background: #FDE7DC; } .luz.medio b, .luz.medio small { color: var(--naranja); }
.luz.no { background: #F8DADB; } .luz.no b { color: var(--carmin); }
.luz.espera b { color: var(--acero); font-weight: 600; }
.kgenv { margin-top: .55rem; font-size: .95rem; color: var(--tinta); }
.items .kprep { color: #0F766E !important; font-weight: 600; }
.items li.total { border-top: 2px solid var(--tinta); }
.items li.total .prod { font-weight: 700; }

/* Encabezado de día */
.dia { display: flex; align-items: baseline; justify-content: space-between; gap: .5rem;
  margin: 1.3rem 0 .5rem; padding-bottom: .3rem; border-bottom: 2px solid var(--tinta); }
.dia b { font-family: 'Barlow Condensed', sans-serif; font-size: 1.35rem; color: var(--tinta); }
.dia.atrasado { border-bottom-color: var(--carmin); }
.dia.atrasado b { color: var(--carmin); }
.dia span { font-size: .9rem; color: var(--acero); white-space: nowrap; }
.stats { display: grid; grid-template-columns: 1fr 1fr; gap: .6rem; margin: .4rem 0 .8rem; }
.stat { background: var(--blanco); border: 1px solid var(--linea); border-radius: 10px; padding: .6rem .85rem; }
.stat b { display: block; font-family: 'Barlow Condensed', sans-serif; font-size: 2.1rem; line-height: 1; color: var(--tinta); }
.stat span { font-size: .88rem; color: var(--acero); }

/* Hoja de ruta */
.ruta-top { display: flex; justify-content: space-between; align-items: baseline; margin: .6rem 0 .3rem; }
.ruta-top b { font-family: 'Barlow Condensed', sans-serif; font-size: 1.5rem; color: var(--tinta); }
.ruta-top span { color: var(--acero); font-size: .95rem; }
.barra-ruta { height: 8px; background: var(--linea); border-radius: 4px; overflow: hidden; margin-bottom: .8rem; }
.barra-ruta div { height: 100%; background: var(--verde); }
.parada { display: flex; gap: .75rem; align-items: flex-start; padding: .7rem .2rem; border-bottom: 1px solid var(--linea); }
.parada .num { flex: 0 0 2.1rem; height: 2.1rem; border-radius: 50%; display: flex; align-items: center;
  justify-content: center; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.15rem;
  background: var(--escarcha); color: var(--acero); border: 1px solid var(--linea); }
.parada.actual { background: var(--blanco); border: 2px solid var(--tinta); border-radius: 10px; padding: .8rem .7rem; }
.parada.actual .num { background: var(--tinta); color: #fff; border-color: var(--tinta); }
.parada.hecha .num { background: #DFF0E5; color: var(--verde); border-color: #DFF0E5; }
.parada.hecha .cli { text-decoration: line-through; color: var(--acero); }
.parada .cli { font-weight: 600; font-size: 1.05rem; color: var(--tinta); line-height: 1.2; }
.parada.actual .cli { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.45rem; }
.parada .dir { color: var(--acero); font-size: .92rem; margin-top: .1rem; }
.parada .nota { margin-top: .35rem; font-size: .9rem; background: var(--escarcha); border-radius: 6px; padding: .3rem .5rem; }

/* Tablero por etapa */
.tablero { display: grid; grid-template-columns: repeat(5, minmax(135px, 1fr)); gap: .5rem; overflow-x: auto;
  padding-bottom: .3rem; margin: .4rem 0 1rem; }
.columna { background: #E3E9EC; border-radius: 10px; padding: .5rem; min-height: 6rem; }
.colh { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.1rem; margin: 0 0 .45rem;
  color: var(--tinta); display: flex; justify-content: space-between; gap: .4rem; }
.colh span { color: var(--acero); }
.ficha { background: var(--blanco); border-radius: 7px; padding: .45rem .55rem; margin-bottom: .4rem;
  border-left: 4px solid var(--acero); font-size: .85rem; line-height: 1.25; }
.ficha b { display: block; color: var(--tinta); font-size: .92rem; }
.ficha small { color: var(--acero); }
.ficha.pendiente { border-left-color: var(--amarillo); } .ficha.faltantes { border-left-color: var(--naranja); }
.ficha.confirmado { border-left-color: var(--azul); } .ficha.preparado { border-left-color: #0F766E; }
.ficha.despachado { border-left-color: var(--violeta); } .ficha.entregado { border-left-color: var(--verde); }
.ficha.atrasada { box-shadow: inset 0 0 0 1px var(--carmin); }

/* Agenda semanal */
.agenda { background: var(--blanco); border: 1px solid var(--linea); border-radius: 10px; padding: .2rem .9rem; margin: .4rem 0 .8rem; }
.agdia { display: flex; gap: .8rem; padding: .7rem 0; border-bottom: 1px solid var(--linea); align-items: flex-start; }
.agdia:last-child { border-bottom: 0; }
.agdia .dl { flex: 0 0 4.2rem; white-space: nowrap; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.15rem;
  color: var(--tinta); line-height: 1.05; }
.agdia .dl small { display: block; font-family: 'Barlow', sans-serif; font-weight: 500; font-size: .8rem; color: var(--acero); }
.agdia.hoy .dl { color: var(--carmin); }
.agdia .tags { flex: 1; }
.agdia .kg { font-size: .85rem; color: var(--acero); margin-top: .15rem; }
.tag { display: inline-block; font-size: .82rem; font-weight: 600; padding: .12rem .5rem; border-radius: 6px; margin: 0 .25rem .25rem 0; }
.tag.pendiente { background: #FBF0DA; color: var(--amarillo); } .tag.faltantes { background: #FDE7DC; color: var(--naranja); }
.tag.confirmado { background: #DEEBF5; color: var(--azul); } .tag.preparado { background: #D5EFEC; color: #0F766E; }
.tag.despachado, .tag.entregado { background: var(--escarcha); color: var(--acero); }
.leyenda { font-size: .82rem; color: var(--acero); margin-bottom: .3rem; }
.leyenda .tag { font-size: .75rem; }

/* Productos */
.items { list-style: none; padding: 0 !important; margin: .2rem 0 .4rem !important; }
.items li { margin: 0 !important; }
.items li { display: flex; align-items: center; gap: .6rem; padding: .5rem 0; border-bottom: 1px solid var(--linea); }
.items li:last-child { border-bottom: 0; }
.items .prod { flex: 1; color: var(--tinta); line-height: 1.25; }
.items .prod small { display: block; color: var(--acero); font-size: .82rem; }
.items .cant { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.15rem;
  color: var(--tinta); white-space: nowrap; }

/* Entregas del chofer */
.destino { font-size: 1rem; color: var(--tinta); margin-top: .3rem; }
.destino a { color: var(--azul); }

/* Secciones y vacíos */
.seccion { font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 1.25rem;
  color: var(--tinta); margin: 1.4rem 0 .4rem; }
.seccion span { color: var(--carmin); }
.vacio { text-align: center; color: var(--acero); padding: 1.6rem 1rem; border: 2px dashed var(--linea);
  border-radius: 10px; }

/* Botones grandes, cómodos para el dedo */
.stButton button, .stFormSubmitButton button, .stLinkButton a { min-height: 2.8rem; font-weight: 600; }
[data-testid="stPills"] button { font-weight: 600; }
@media (max-width: 640px) {
  .block-container { padding-left: .8rem; padding-right: .8rem; }
  .cliente { font-size: 1.4rem; }
  .acceso .marca { font-size: 2.8rem; }
}
</style>
"""


# ----------------------------------------------------------------------------
# Base de datos
# ----------------------------------------------------------------------------
def en_la_nube():
    """True si la app corre en Streamlit Community Cloud."""
    return os.path.isdir("/mount/src") or os.getcwd().startswith("/mount/src")


def _db_url():
    url = None
    try:
        url = st.secrets.get("DATABASE_URL")
    except Exception:
        pass
    url = url or os.environ.get("DATABASE_URL")
    if not url:
        if en_la_nube():
            # En la nube, un archivo local se borra en cada reinicio: no se usa nunca.
            st.error("Falta configurar la base de datos (DATABASE_URL en los Secrets de la app). "
                     "Hasta que se configure, la app no guarda nada para no perder datos.")
            st.caption("Manage app → ⋮ → Settings → Secrets. Tiene que haber una línea que empiece con "
                       'DATABASE_URL = "postgresql://...')
            st.stop()
        url = "sqlite:///pedidos.db"
    # Supabase da direcciones "postgresql://" o "postgres://": se usa el conector psycopg (versión 3)
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            url = "postgresql+psycopg://" + url[len(prefijo):]
    return url


@st.cache_resource
def engine():
    # Sin "pre_ping": ahorra un viaje a la base en cada consulta. Las conexiones se renuevan cada 4 minutos
    # y, si alguna se cortó, la consulta se reintenta sola (ver _con_reintento).
    eng = create_engine(_db_url(), pool_recycle=240, pool_size=5, max_overflow=10)
    if eng.dialect.name == "postgresql":
        from sqlalchemy import event

        @event.listens_for(eng, "connect")
        def _limites(dbapi_con, _registro):
            # Si una conexión queda trabada a mitad de una operación, la base la corta sola al minuto
            # (así no bloquea a los demás usuarios).
            cur = dbapi_con.cursor()
            cur.execute("SET idle_in_transaction_session_timeout = '60s'")
            cur.close()
            dbapi_con.commit()
    return eng


# Columnas agregadas en versiones posteriores (se agregan solas a bases ya existentes, sin borrar datos)
COLUMNAS_NUEVAS = {
    "clientes": [("base", "TEXT"), ("razon_social", "TEXT"), ("creado_por", "INTEGER"), ("creado_en", "TEXT"),
                 ("vendedor_id", "INTEGER")],
    "pedidos": [("preparado_por", "INTEGER"), ("preparado_en", "TEXT"), ("vehiculo_id", "INTEGER"),
                ("orden_ruta", "INTEGER"), ("modalidad", "TEXT"), ("horario", "TEXT")],
    "pedido_items": [("kilos_preparados", "REAL")],
}


def _crear_tablas(eng):
    pg = eng.dialect.name == "postgresql"
    pk = "SERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    sentencias = [
        f"""CREATE TABLE IF NOT EXISTS usuarios (
            id {pk}, usuario TEXT UNIQUE NOT NULL, nombre TEXT NOT NULL,
            clave TEXT NOT NULL, roles TEXT NOT NULL, activo INTEGER NOT NULL DEFAULT 1)""",
        f"""CREATE TABLE IF NOT EXISTS clientes (
            id {pk}, nombre TEXT NOT NULL, direccion TEXT, localidad TEXT, telefono TEXT,
            ubicacion TEXT, activo INTEGER NOT NULL DEFAULT 1)""",
        f"""CREATE TABLE IF NOT EXISTS productos (
            id {pk}, codigo TEXT, nombre TEXT NOT NULL, rubro TEXT, activo INTEGER NOT NULL DEFAULT 1)""",
        f"""CREATE TABLE IF NOT EXISTS pedidos (
            id {pk}, cliente_id INTEGER NOT NULL, vendedor_id INTEGER NOT NULL,
            fecha_carga TEXT NOT NULL, fecha_entrega TEXT NOT NULL, observaciones TEXT,
            estado TEXT NOT NULL, preparacion_id INTEGER, preparacion_en TEXT,
            despacho_id INTEGER, despachado_en TEXT, chofer_id INTEGER,
            entregado_en TEXT, entrega_obs TEXT)""",
        f"""CREATE TABLE IF NOT EXISTS pedido_items (
            id {pk}, pedido_id INTEGER NOT NULL, producto_id INTEGER NOT NULL,
            cantidad REAL NOT NULL, unidad TEXT NOT NULL, nota TEXT,
            stock TEXT NOT NULL DEFAULT 'pendiente', cantidad_disponible REAL)""",
        f"""CREATE TABLE IF NOT EXISTS historial (
            id {pk}, pedido_id INTEGER NOT NULL, fecha TEXT NOT NULL,
            usuario_id INTEGER, accion TEXT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS vehiculos (
            id {pk}, nombre TEXT NOT NULL, activo INTEGER NOT NULL DEFAULT 1)""",
    ]
    with eng.begin() as c:
        if pg:
            # Si dos personas abren la app a la vez, la segunda espera a que la primera termine (no se pisan)
            c.execute(text("SET LOCAL lock_timeout = '15s'"))
            c.execute(text("SELECT pg_advisory_xact_lock(732101)"))
        for sentencia in sentencias:
            c.execute(text(sentencia))
        for tabla, cols in COLUMNAS_NUEVAS.items():
            if pg:
                existentes = set(c.execute(text(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = :t "
                    "AND table_schema = current_schema()"), {"t": tabla}).scalars())
            else:
                existentes = {fila[1] for fila in c.execute(text(f"PRAGMA table_info({tabla})"))}
            for nombre, tipo in cols:
                if nombre in existentes:
                    continue
                c.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {'IF NOT EXISTS ' if pg else ''}{nombre} {tipo}"))
                if (tabla, nombre) == ("clientes", "vendedor_id"):
                    # Los clientes ya cargados quedan a nombre del vendedor que los dio de alta
                    c.execute(text("""UPDATE clientes SET vendedor_id = creado_por WHERE creado_por IN
                                      (SELECT id FROM usuarios WHERE roles LIKE '%vendedor%')"""))
        # Vehículos iniciales (solo la primera vez)
        if c.execute(text("SELECT COUNT(*) FROM vehiculos")).scalar() == 0:
            for nombre in VEHICULOS_INICIALES:
                c.execute(text("INSERT INTO vehiculos (nombre) VALUES (:n)"), {"n": nombre})


def preparar_base():
    """Crea o actualiza la estructura de la base. Reintenta si la base está ocupada un momento."""
    import time
    for intento in range(4):
        try:
            _crear_tablas(engine())
            return
        except Exception as e:
            texto = str(e).lower()
            # Con contraseña incorrecta no se reintenta: cada intento fallido acerca un bloqueo de Supabase
            if intento == 3 or "authentication" in texto or "password" in texto or "circuitbreaker" in texto:
                raise
            time.sleep(1.5 * (intento + 1))


def _con_reintento(funcion):
    """Si la conexión se había cortado (pasa en la nube tras un rato sin uso), reintenta una vez."""
    from sqlalchemy.exc import DBAPIError, PendingRollbackError
    try:
        return funcion()
    except PendingRollbackError:
        return funcion()
    except DBAPIError as e:
        if getattr(e, "connection_invalidated", False):
            return funcion()
        raise


# Productos de cada pedido, guardados durante una misma carga de pantalla (evita una consulta por pedido)
_ITEMS = {}


def q(sql, **p) -> pd.DataFrame:
    def _f():
        with engine().connect() as c:
            res = c.execute(text(sql), p)
            return pd.DataFrame(res.fetchall(), columns=list(res.keys()))
    return _con_reintento(_f)


def ex(sql, **p):
    _ITEMS.clear()

    def _f():
        with engine().begin() as c:
            c.execute(text(sql), p)
    return _con_reintento(_f)


def ins(sql, **p) -> int:
    _ITEMS.clear()

    def _f():
        with engine().begin() as c:
            return c.execute(text(sql + " RETURNING id"), p).scalar()
    return _con_reintento(_f)


def v(x):
    """Devuelve None si el valor está vacío (None/NaN/""), si no el valor."""
    if x is None:
        return None
    try:
        if pd.isna(x):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(x, str) and not x.strip():
        return None
    return x


def ahora() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M")


def log(pedido_id, accion):
    ex("INSERT INTO historial (pedido_id, fecha, usuario_id, accion) VALUES (:p, :f, :u, :a)",
       p=int(pedido_id), f=ahora(), u=yo()["id"], a=accion)


# ----------------------------------------------------------------------------
# Usuarios y acceso
# ----------------------------------------------------------------------------
def codigo_alta():
    """Código para crear el primer administrador (se define en los Secrets de la nube). Vacío = no se pide."""
    try:
        return str(st.secrets.get("CODIGO_ALTA", "") or "")
    except Exception:
        return os.environ.get("CODIGO_ALTA", "")


def hash_clave(clave, sal=None):
    sal = sal or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), 200_000).hex()
    return f"{sal}${h}"


def clave_ok(clave, guardada):
    sal, _ = guardada.split("$", 1)
    return secrets.compare_digest(hash_clave(clave, sal), guardada)


def yo():
    return st.session_state["usuario"]


def es_admin():
    return "admin" in yo()["roles"]


def tiene(rol):
    roles = yo()["roles"]
    return rol in roles or "admin" in roles


def pantalla_acceso():
    st.markdown('<div class="acceso"><div class="marca">Traslasierra<small>Pedidos mayoristas</small></div>'
                '<div class="raya"></div></div>', unsafe_allow_html=True)
    hay_usuarios = q("SELECT COUNT(*) AS n FROM usuarios")["n"].iloc[0] > 0

    if not hay_usuarios:
        st.info("Es la primera vez que se abre la app. Creá el usuario administrador para empezar.")
        with st.form("crear_admin"):
            usuario = st.text_input("Usuario")
            nombre = st.text_input("Nombre y apellido")
            c1 = st.text_input("Contraseña", type="password")
            c2 = st.text_input("Repetir contraseña", type="password")
            cod = st.text_input("Código de alta", type="password",
                                help="Está en la configuración (Secrets) de la app.") if codigo_alta() else ""
            if st.form_submit_button("Crear administrador", type="primary"):
                if codigo_alta() and not secrets.compare_digest(cod, codigo_alta()):
                    st.error("El código de alta no es correcto.")
                elif not usuario or not nombre or len(c1) < 6:
                    st.error("Completá todo. La contraseña debe tener al menos 6 caracteres.")
                elif c1 != c2:
                    st.error("Las contraseñas no coinciden.")
                else:
                    ex("INSERT INTO usuarios (usuario, nombre, clave, roles) VALUES (:u, :n, :c, 'admin')",
                       u=usuario.strip().lower(), n=nombre.strip(), c=hash_clave(c1))
                    st.success("Listo. Ahora ingresá.")
                    st.rerun()
        return

    with st.form("login"):
        usuario = st.text_input("Usuario")
        clave = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Ingresar", type="primary", width="stretch"):
            df = q("SELECT * FROM usuarios WHERE usuario = :u AND activo = 1", u=usuario.strip().lower())
            if df.empty or not clave_ok(clave, df["clave"].iloc[0]):
                st.error("Usuario o contraseña incorrectos.")
            else:
                r = df.iloc[0]
                st.session_state["usuario"] = {
                    "id": int(r["id"]), "nombre": r["nombre"], "roles": r["roles"].split(","),
                }
                st.rerun()


# ----------------------------------------------------------------------------
# Utilidades de pedidos
# ----------------------------------------------------------------------------
def fmt_cant(cant, unidad):
    if cant is None or pd.isna(cant):
        return "—"
    if unidad == "kg":
        return f"{cant:,.1f} kg".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{int(round(cant))} u."


def fmt_kg(x):
    """Kilos con dos decimales, como la balanza: 19,75 kg."""
    if v(x) is None:
        return "—"
    return f"{x:,.2f} kg".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_fecha(iso):
    if v(iso) is None:
        return "—"
    try:
        return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d/%m/%Y") + (iso[10:] if len(iso) > 10 else "")
    except ValueError:
        return iso


PEDIDOS_SQL = """
SELECT p.*, c.nombre AS cliente, c.direccion, c.localidad, c.telefono, c.ubicacion, c.base, c.razon_social,
       v.nombre AS vendedor, ch.nombre AS chofer, ve.nombre AS vehiculo
FROM pedidos p
JOIN clientes c ON c.id = p.cliente_id
JOIN usuarios v ON v.id = p.vendedor_id
LEFT JOIN usuarios ch ON ch.id = p.chofer_id
LEFT JOIN vehiculos ve ON ve.id = p.vehiculo_id
"""


ITEMS_SQL = """SELECT i.*, pr.nombre AS producto, pr.codigo FROM pedido_items i
               JOIN productos pr ON pr.id = i.producto_id"""


def pedidos(where="1=1", orden="p.fecha_entrega, p.id", **p):
    df = q(f"{PEDIDOS_SQL} WHERE {where} ORDER BY {orden}", **p)
    # Trae de una sola vez los productos de todos estos pedidos
    faltan = [int(x) for x in df["id"] if int(x) not in _ITEMS]
    if faltan:
        todos = q(f"{ITEMS_SQL} WHERE i.pedido_id IN ({','.join(map(str, faltan))}) ORDER BY i.id")
        for pid in faltan:
            _ITEMS[pid] = todos[todos["pedido_id"] == pid].reset_index(drop=True)
    return df


def items(pedido_id):
    pid = int(pedido_id)
    if pid not in _ITEMS:
        _ITEMS[pid] = q(f"{ITEMS_SQL} WHERE i.pedido_id = :p ORDER BY i.id", p=pid)
    return _ITEMS[pid]


def es_retiro(r):
    return v(r.get("modalidad")) == "retiro"


def texto_entrega(r, corto=False):
    """ej.: 'Envío lun 7 dic, 10 a 12 hs' o 'Retira el cliente mar 8 dic, 16 hs'."""
    tipo = "Retira" if es_retiro(r) else "Envío"
    if not corto and es_retiro(r):
        tipo = "Retira el cliente"
    hora = f", {r['horario']}" if v(r.get("horario")) else ""
    return f"{tipo} {fecha_corta(r['fecha_entrega'])}{hora}"


def kilos_preparados(df_items):
    k = df_items["kilos_preparados"].dropna()
    return float(k.sum()) if not k.empty else None


def tabla_items(df, con_stock=True):
    filas = []
    for _, r in df.iterrows():
        nota = f"<small>{esc(r['nota'])}</small>" if v(r["nota"]) else ""
        estado = ""
        if con_stock and r["stock"] != "pendiente":
            texto = STOCK[r["stock"]]
            if r["stock"] == "parcial":
                texto += f": {fmt_cant(r['cantidad_disponible'], r['unidad'])}"
            estado = chip(r["stock"], texto)
        prep = ""
        if v(r.get("kilos_preparados")) is not None:
            prep = f'<small class="kprep">Preparado: {fmt_kg(r["kilos_preparados"])}</small>'
        filas.append(f'<li><span class="prod">{esc(r["producto"])}{nota}{prep}</span>'
                     f'<span class="cant">{fmt_cant(r["cantidad"], r["unidad"])}</span>{estado}</li>')
    total = kilos_preparados(df) if "kilos_preparados" in df else None
    pie = (f'<li class="total"><span class="prod">Total preparado</span>'
           f'<span class="cant">{fmt_kg(total)}</span></li>') if total else ""
    st.markdown(f'<ul class="items">{"".join(filas)}{pie}</ul>', unsafe_allow_html=True)


def link_mapa(r):
    if v(r.get("ubicacion")):
        return r["ubicacion"]
    dir_ = " ".join(x for x in [v(r.get("direccion")), v(r.get("localidad"))] if x)
    if not dir_:
        return None
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(dir_)


def cabecera(r, mostrar_vendedor=True):
    meta = [f"<span><b>{html.escape(texto_entrega(r))}</b></span>"]
    if v(r.get("base")):
        meta.append(f"<span><b>{esc(r['base'])}</b>" + (f", {esc(r['razon_social'])}" if v(r.get("razon_social")) else "")
                    + "</span>")
    if mostrar_vendedor:
        meta.append(f"<span>Vende {esc(r['vendedor'])}</span>")
    if r["estado"] == "despachado" and v(r.get("chofer")):
        meta.append(f"<span>Lleva {esc(r['chofer'])}" + (f" en {esc(r['vehiculo'])}" if v(r.get("vehiculo")) else "")
                    + "</span>")
    obs = f'<div class="obs">{esc(r["observaciones"])}</div>' if v(r.get("observaciones")) else ""
    st.markdown(
        f'<div class="pedido {r["estado"]}">'
        f'<div class="pedido-top"><span class="nro">Pedido #{r["id"]}</span>{chip(r["estado"], ESTADOS[r["estado"]])}</div>'
        f'<div class="cliente">{esc(r["cliente"])}</div>'
        f'<div class="meta">{"".join(meta)}</div>{obs}{avance(r["estado"])}</div>',
        unsafe_allow_html=True)


def titulo_exp(r):
    return f"#{r['id']}  {r['cliente']}, entrega {fecha_corta(r['fecha_entrega'])}"


def esc(x):
    return html.escape(str(v(x) or ""))


def fecha_corta(iso):
    if v(iso) is None:
        return "—"
    d = datetime.strptime(iso[:10], "%Y-%m-%d").date()
    hoy = date.today()
    if d == hoy:
        return "hoy"
    if d == hoy + timedelta(days=1):
        return "mañana"
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}"


def chip(clase, texto):
    return f'<span class="chip {clase}">{html.escape(texto)}</span>'


def avance(estado):
    if estado == "cancelado":
        return ""
    n = AVANCE[estado]
    pasos = []
    for i, nombre in enumerate(ETAPAS, start=1):
        if i <= n:
            clase = "hecho"
        elif i == n + 1:
            clase = "alerta" if estado == "faltantes" else "actual"
        else:
            clase = ""
        pasos.append(f'<div class="paso {clase}">{nombre}</div>')
    return f'<div class="track">{"".join(pasos)}</div>'


def seccion(texto, n=None):
    extra = f" <span>{n}</span>" if n else ""
    st.markdown(f'<div class="seccion">{html.escape(texto)}{extra}</div>', unsafe_allow_html=True)


def vacio(texto):
    st.markdown(f'<div class="vacio">{html.escape(texto)}</div>', unsafe_allow_html=True)


def barra(subtitulo, nombre=None, funciones=None):
    quien = ""
    if nombre:
        quien = f'<div class="quien"><b>{html.escape(nombre)}</b><br>{html.escape(funciones or "")}</div>'
    st.markdown(f'<div class="barra"><div class="marca">Traslasierra<small>{html.escape(subtitulo)}</small></div>'
                f'{quien}</div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Vendedor
# ----------------------------------------------------------------------------
BASES = ["DB3", "DB4"]


def form_alta_cliente(prefijo):
    """Alta de cliente con las reglas del frigorífico. Devuelve el id creado o None."""
    k = st.session_state.setdefault(f"_{prefijo}_n", 0)
    base = st.segmented_control("¿En qué base va el cliente?", BASES, key=f"{prefijo}_base_{k}")
    nombre = st.text_input("Nombre del comercio", key=f"{prefijo}_nom_{k}",
                           help="El nombre con el que lo van a buscar al cargar pedidos.")
    razon = ""
    if base == "DB3":
        razon = st.text_input("Razón social", key=f"{prefijo}_rs_{k}")
    tel = st.text_input("Número de contacto", key=f"{prefijo}_tel_{k}")
    dire = st.text_input("Dirección", key=f"{prefijo}_dir_{k}")
    loc = st.text_input("Localidad (opcional)", key=f"{prefijo}_loc_{k}")
    if st.button("Guardar cliente", key=f"{prefijo}_ok_{k}", type="primary"):
        faltan = []
        if not base:
            faltan.append("elegir DB3 o DB4")
        if not nombre.strip():
            faltan.append("nombre del comercio")
        if base == "DB3" and not razon.strip():
            faltan.append("razón social")
        if not tel.strip():
            faltan.append("número de contacto")
        if not dire.strip():
            faltan.append("dirección")
        if faltan:
            st.error("No se guardó. Falta: " + ", ".join(faltan) + ".")
            return None
        existe = q("SELECT id, vendedor_id FROM clientes WHERE LOWER(nombre) = :n", n=nombre.strip().lower())
        if not existe.empty:
            dueno = v(existe["vendedor_id"].iloc[0])
            if es_admin() or (dueno is not None and int(dueno) == yo()["id"]):
                st.error("Ya existe un cliente con ese nombre. Buscalo en la lista.")
            else:
                st.error("Ese cliente ya está cargado en el sistema. Pedile al administrador que te lo asigne.")
            return None
        dueno = yo()["id"] if "vendedor" in yo()["roles"] else None
        nid = ins("""INSERT INTO clientes (nombre, razon_social, base, telefono, direccion, localidad, creado_por, creado_en,
                     vendedor_id) VALUES (:n, :rs, :b, :t, :d, :l, :u, :f, :ve)""",
                  n=nombre.strip(), rs=(razon.strip() if base == "DB3" else None), b=base, t=tel.strip(),
                  d=dire.strip(), l=loc.strip(), u=yo()["id"], f=ahora(), ve=dueno)
        st.session_state[f"_{prefijo}_n"] = k + 1  # deja el formulario en blanco
        return nid
    return None


def pagina_nuevo_pedido():
    carrito = st.session_state.setdefault("carrito", [])

    if es_admin():
        clientes = q("SELECT id, nombre, localidad, base FROM clientes WHERE activo = 1 ORDER BY nombre")
    else:
        clientes = q("SELECT id, nombre, localidad, base FROM clientes WHERE activo = 1 AND vendedor_id = :v "
                     "ORDER BY nombre", v=yo()["id"])
        if clientes.empty:
            st.info("Todavía no tenés clientes. Dalos de alta acá abajo o pedile al administrador que te los asigne.")
    productos = q("SELECT id, codigo, nombre FROM productos WHERE activo = 1 ORDER BY nombre")

    op_cli = {int(r.id): r.nombre + (f" — {r.localidad}" if v(r.localidad) else "") + (f"  ({r.base})" if v(r.base) else "")
              for r in clientes.itertuples()}
    if "_cliente_pendiente" in st.session_state:
        st.session_state["np_cliente"] = st.session_state.pop("_cliente_pendiente")
    cliente_id = st.selectbox("Cliente", options=list(op_cli), format_func=op_cli.get, index=None,
                              placeholder="Escribí para buscar el cliente", key="np_cliente")

    with st.expander("El cliente no está en la lista: darlo de alta"):
        nid = form_alta_cliente("np")
        if nid:
            st.session_state["_cliente_pendiente"] = nid
            st.session_state["aviso"] = "Cliente guardado y elegido para este pedido."
            st.rerun()

    modalidad = st.segmented_control("¿Cómo se entrega?", ["envio", "retiro"], key="np_modalidad",
                                     format_func={"envio": "Lo enviamos", "retiro": "Retira el cliente"}.get)
    c1, c2 = st.columns(2)
    fecha_entrega = c1.date_input("Fecha de retiro" if modalidad == "retiro" else "Fecha de entrega",
                                  value=date.today() + timedelta(days=1), min_value=date.today(),
                                  format="DD/MM/YYYY")
    horario = c2.text_input("Horario aproximado" + ("" if modalidad == "retiro" else " (opcional)"),
                            key="np_horario", placeholder="ej.: 10 a 12 hs")

    seccion("Productos")
    if productos.empty:
        st.warning("Todavía no hay productos cargados. Pedile al administrador que los importe.")
    op_prod = {int(r.id): (f"{r.nombre}" + (f"  [{r.codigo}]" if r.codigo else "")) for r in productos.itertuples()}
    with st.form("agregar_item", clear_on_submit=True):
        prod = st.selectbox("Producto", options=list(op_prod), format_func=op_prod.get, index=None,
                            placeholder="Escribí para buscar el producto")
        c1, c2 = st.columns(2)
        cant = c1.number_input("Cantidad", min_value=0.0, step=1.0, value=None, placeholder="0")
        unidad = c2.radio("En", ["kg", "unidades"], horizontal=True)
        nota = st.text_input("Nota (opcional)", placeholder="ej.: cortado en bifes, sin grasa…")
        if st.form_submit_button("Agregar al pedido"):
            if prod is None or not cant:
                st.error("Elegí el producto y la cantidad.")
            else:
                carrito.append({"producto_id": prod, "producto": op_prod[prod], "cantidad": float(cant),
                                "unidad": unidad, "nota": nota.strip()})

    if carrito:
        for i, it in enumerate(carrito):
            c1, c2 = st.columns([6, 1])
            c1.write(f"• **{it['producto']}** — {fmt_cant(it['cantidad'], it['unidad'])}"
                     + (f"  _({it['nota']})_" if v(it["nota"]) else ""))
            if c2.button("🗑", key=f"del_{i}", help="Quitar"):
                carrito.pop(i)
                st.rerun()
    else:
        st.caption("Todavía no agregaste productos.")

    obs = st.text_area("Observaciones del pedido (opcional)", key="np_obs")

    if st.button("Enviar pedido", type="primary", width="stretch"):
        if cliente_id is None:
            st.error("Elegí el cliente.")
        elif modalidad is None:
            st.error("Elegí si lo enviamos o lo retira el cliente.")
        elif modalidad == "retiro" and not horario.strip():
            st.error("Poné el horario aproximado en que retira el cliente.")
        elif not carrito:
            st.error("Agregá al menos un producto.")
        else:
            pid = ins("""INSERT INTO pedidos (cliente_id, vendedor_id, fecha_carga, fecha_entrega, observaciones, estado,
                         modalidad, horario) VALUES (:c, :v, :fc, :fe, :o, 'pendiente', :m, :h)""",
                      c=cliente_id, v=yo()["id"], fc=ahora(), fe=fecha_entrega.isoformat(), o=obs.strip(),
                      m=modalidad, h=horario.strip() or None)
            for it in carrito:
                ex("""INSERT INTO pedido_items (pedido_id, producto_id, cantidad, unidad, nota)
                      VALUES (:p, :pr, :c, :u, :n)""",
                   p=pid, pr=it["producto_id"], c=it["cantidad"], u=it["unidad"], n=it["nota"])
            log(pid, "Pedido cargado")
            st.session_state["carrito"] = []
            for k in ("np_cliente", "np_obs", "np_modalidad", "np_horario"):
                st.session_state.pop(k, None)
            st.session_state["aviso"] = f"✅ Pedido Nº {pid} enviado a preparación."
            st.rerun()


def resumen_stock(pedido_id, estado):
    """Devuelve (clase de color, texto) del stock de un pedido, para el vendedor."""
    if estado == "pendiente":
        return "espera", "Esperando confirmación"
    its = items(pedido_id)
    marcas = set(its["stock"])
    if marcas <= {"ok"}:
        return "si", "Hay todo"
    if marcas <= {"sin_stock"}:
        return "no", "Sin stock"
    return "medio", "Parcial"


def fecha_hora(iso):
    if v(iso) is None:
        return ""
    return f"{fecha_corta(iso)}, {iso[11:16]}"


def semaforo(r):
    """Tarjeta simple para el vendedor: cliente, entrega y tres estados (stock, despachado, entregado)."""
    clase_st, texto_st = resumen_stock(r["id"], r["estado"])
    kg = kilos_preparados(items(r["id"])) if v(r.get("despachado_en")) else None
    salio = v(r.get("despachado_en"))
    llego = v(r.get("entregado_en")) and r["estado"] == "entregado"
    cancelado = r["estado"] == "cancelado"

    def caja(titulo, clase, valor, detalle=""):
        det = f"<small>{html.escape(detalle)}</small>" if detalle else ""
        return f'<div class="luz {clase}"><span>{titulo}</span><b>{html.escape(valor)}</b>{det}</div>'

    if cancelado:
        luces = caja("Pedido", "no", "Cancelado")
    else:
        luces = (caja("Stock", clase_st, texto_st)
                 + caja("Retiró" if es_retiro(r) else "Despachado", "si" if salio else "espera",
                        ("Sí" if salio else "Todavía no"),
                        (fecha_hora(r["despachado_en"]) + (f", {fmt_kg(kg)}" if kg else "")) if salio else "")
                 + caja("Entregado", "si" if llego else "espera", "Sí" if llego else "Todavía no",
                        fecha_hora(r["entregado_en"]) if llego else ""))
    st.markdown(
        f'<div class="pedido-v"><div class="pedido-top"><span class="nro">Pedido #{r["id"]}</span>'
        f'<span class="nro">{html.escape(texto_entrega(r, corto=True))}</span></div>'
        f'<div class="cliente">{esc(r["cliente"])}</div><div class="luces">{luces}</div>'
        + (f'<div class="kgenv">{"Retiró" if es_retiro(r) else "Se enviaron"} <b>{fmt_kg(kg)}</b></div>' if kg else "")
        + '</div>',
        unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Avisos de pedidos nuevos (mientras la app está abierta)
# ----------------------------------------------------------------------------
SONIDO_AVISO = """
<script>
try {
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const tono = (frec, inicio, dur) => {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = "sine"; o.frequency.value = frec;
    g.gain.setValueAtTime(0.0001, ctx.currentTime + inicio);
    g.gain.exponentialRampToValueAtTime(0.35, ctx.currentTime + inicio + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + inicio + dur);
    o.connect(g); g.connect(ctx.destination);
    o.start(ctx.currentTime + inicio); o.stop(ctx.currentTime + inicio + dur + 0.05);
  };
  tono(880, 0, 0.25); tono(1175, 0.3, 0.35);
} catch (e) {}
try { window.parent.document.title = "🔔 Pedido nuevo — Traslasierra"; } catch (e) {}
</script>
"""


def vigilar_pedidos_nuevos():
    """Para preparación: cada 20 segundos revisa si entraron pedidos nuevos y avisa con sonido y cartel."""

    @st.fragment(run_every="20s")
    def _vigilar():
        df = q("""SELECT p.id, c.nombre AS cliente, p.fecha_entrega FROM pedidos p
                  JOIN clientes c ON c.id = p.cliente_id WHERE p.estado = 'pendiente' ORDER BY p.id""")
        actuales = {int(x) for x in df["id"]}
        vistos = st.session_state.get("_pedidos_vistos")
        if vistos is None:  # primera vez en esta sesión: lo que ya está no se avisa
            st.session_state["_pedidos_vistos"] = actuales
            return
        nuevos = df[~df["id"].isin(vistos)]
        st.session_state["_pedidos_vistos"] = vistos | actuales
        if not nuevos.empty:
            st.session_state["_avisos_nuevos"] = [
                f"Llegó un pedido nuevo: #{r.id} {r.cliente}, entrega {fecha_corta(r.fecha_entrega)}"
                for r in nuevos.itertuples()]
            st.rerun(scope="app")  # actualiza la pantalla y los contadores

    _vigilar()


def mostrar_avisos_nuevos():
    avisos = st.session_state.pop("_avisos_nuevos", None)
    if not avisos:
        return
    for texto in avisos:
        st.toast(texto, icon="📦", duration="long")
    n = len(avisos)
    st.info(f"🔔 {'Llegó un pedido nuevo' if n == 1 else f'Llegaron {n} pedidos nuevos'}. "
            "Lo vas a encontrar en Preparación, para confirmar el stock.")
    components.html(SONIDO_AVISO, height=0)


def pagina_mis_pedidos():
    yo_id = yo()["id"]

    falt = pedidos("p.vendedor_id = :v AND p.estado = 'faltantes'", v=yo_id)
    if not falt.empty:
        seccion("Necesitan tu respuesta", len(falt))
        st.caption("Falta stock de algún producto. Hablá con el cliente y elegí qué hacer.")
        for _, r in falt.iterrows():
            semaforo(r)
            tabla_items(items(r["id"]))
            c1, c2 = st.columns(2)
            if c1.button("Seguir con lo que hay", key=f"seguir_{r['id']}", type="primary", width="stretch"):
                ex("UPDATE pedidos SET estado = 'confirmado' WHERE id = :i", i=int(r["id"]))
                log(r["id"], "Vendedor aceptó seguir con lo disponible")
                st.rerun()
            if c2.button("Cancelar pedido", key=f"canc_f_{r['id']}", width="stretch"):
                ex("UPDATE pedidos SET estado = 'cancelado' WHERE id = :i", i=int(r["id"]))
                log(r["id"], "Vendedor canceló el pedido por faltantes")
                st.rerun()

    curso = pedidos("p.vendedor_id = :v AND p.estado IN ('pendiente','confirmado','preparado','despachado')",
                    v=yo_id)
    seccion("En curso", len(curso))
    if curso.empty:
        vacio("No tenés pedidos en curso. Cargá uno desde Nuevo pedido.")
    for _, r in curso.iterrows():
        semaforo(r)
        with st.expander("Ver productos"):
            tabla_items(items(r["id"]), con_stock=r["estado"] != "pendiente")
            if r["estado"] == "pendiente":
                if st.button("Cancelar pedido", key=f"canc_{r['id']}"):
                    ex("UPDATE pedidos SET estado = 'cancelado' WHERE id = :i AND estado = 'pendiente'", i=int(r["id"]))
                    log(r["id"], "Vendedor canceló el pedido")
                    st.rerun()

    desde = (date.today() - timedelta(days=30)).isoformat()
    cerr = pedidos("p.vendedor_id = :v AND p.estado IN ('entregado','cancelado') AND p.fecha_entrega >= :d",
                   orden="p.id DESC", v=yo_id, d=desde)
    seccion("Entregados en los últimos 30 días", len(cerr))
    if cerr.empty:
        st.caption("Todavía no hay pedidos entregados.")
    for _, r in cerr.iterrows():
        semaforo(r)


# ----------------------------------------------------------------------------
# Preparación (confirma stock)
# ----------------------------------------------------------------------------
def titulo_dia(iso):
    d = datetime.strptime(iso[:10], "%Y-%m-%d").date()
    hoy = date.today()
    extra = ""
    if d == hoy:
        extra = ", hoy"
    elif d == hoy + timedelta(days=1):
        extra = ", mañana"
    elif d < hoy:
        extra = ", atrasado"
    return f"{DIAS_LARGO[d.weekday()]} {d.day} {MESES[d.month - 1]}{extra}"


def filtro_dias(df, key):
    """Botones para ver un día puntual. Los días ya pasados se juntan en 'Atrasados'."""
    if df.empty:
        return df
    hoy = date.today().isoformat()
    cuenta = df["fecha_entrega"].value_counts()
    atrasados = int(cuenta[cuenta.index < hoy].sum())
    opciones = ["todos"] + (["atrasados"] if atrasados else []) + sorted(f for f in cuenta.index if f >= hoy)

    def etiqueta(o):
        if o == "todos":
            return f"Todos ({len(df)})"
        if o == "atrasados":
            return f"Atrasados ({atrasados})"
        d = datetime.strptime(o, "%Y-%m-%d").date()
        nombre = "Hoy" if d == date.today() else DIAS_LARGO[d.weekday()][:3]
        return f"{nombre} {d.day} ({int(cuenta[o])})"

    sel = st.pills("Día de entrega", opciones, default="todos", key=key, format_func=etiqueta) or "todos"
    if sel == "todos":
        return df
    if sel == "atrasados":
        return df[df["fecha_entrega"] < hoy]
    return df[df["fecha_entrega"] == sel]


def por_dia(df, mostrar):
    """Muestra los pedidos agrupados por día de entrega, con un título por día."""
    hoy = date.today().isoformat()
    for fecha, grupo in df.sort_values(["fecha_entrega", "id"]).groupby("fecha_entrega", sort=True):
        n = len(grupo)
        clase = "dia atrasado" if fecha < hoy else "dia"
        st.markdown(f'<div class="{clase}"><b>{titulo_dia(fecha)}</b><span>{n} pedido{"s" if n != 1 else ""}</span></div>',
                    unsafe_allow_html=True)
        for _, r in grupo.iterrows():
            mostrar(r)


def confirmar_stock(r):
    with st.expander("Confirmar stock", expanded=False):
        its = items(r["id"])
        respuestas = {}
        for _, it in its.iterrows():
            nota = f"<small>{esc(it['nota'])}</small>" if v(it["nota"]) else ""
            st.markdown(f'<ul class="items"><li><span class="prod">{esc(it["producto"])}{nota}</span>'
                        f'<span class="cant">{fmt_cant(it["cantidad"], it["unidad"])}</span></li></ul>',
                        unsafe_allow_html=True)
            est = st.segmented_control("Stock", ["Hay", "Parcial", "No hay"], default="Hay",
                                       key=f"st_{it['id']}", label_visibility="collapsed")
            est = est or "Hay"
            disp = 0.0
            if est == "Parcial":
                disp = st.number_input(f"¿Cuánto hay? ({it['unidad']})", min_value=0.0, step=1.0,
                                       key=f"disp_{it['id']}")
            respuestas[int(it["id"])] = (est, disp)
        if st.button("Confirmar stock", type="primary", key=f"conf_{r['id']}", width="stretch"):
            mapa = {"Hay": "ok", "Parcial": "parcial", "No hay": "sin_stock"}
            if any(e == "Parcial" and d <= 0 for e, d in respuestas.values()):
                st.error("En los productos marcados como Parcial, poné cuánto hay disponible.")
                return
            for iid, (e, d) in respuestas.items():
                ex("UPDATE pedido_items SET stock = :s, cantidad_disponible = :d WHERE id = :i",
                   s=mapa[e], d=(d if e == "Parcial" else None), i=iid)
            faltan = any(e != "Hay" for e, _ in respuestas.values())
            ex("UPDATE pedidos SET estado = :e, preparacion_id = :u, preparacion_en = :f WHERE id = :i",
               e="faltantes" if faltan else "confirmado", u=yo()["id"], f=ahora(), i=int(r["id"]))
            log(r["id"], "Stock confirmado con faltantes — se avisó al vendedor" if faltan else "Stock confirmado completo")
            st.session_state["aviso"] = (f"Pedido #{r['id']}: se avisó al vendedor de los faltantes." if faltan
                                         else f"Pedido #{r['id']}: stock confirmado. Pasó a Por preparar.")
            st.rerun()


def confirmar_preparacion(r):
    its = items(r["id"])
    with st.expander("Cargar kilos y confirmar preparación", expanded=False):
        st.caption("Pesá cada producto y anotá los kilos reales, también de lo que se pidió por unidad. "
                   "Son los que va a ver despacho para el remito.")
        kilos = {}
        for _, it in its.iterrows():
            if it["stock"] == "sin_stock":
                st.markdown(f"~~{it['producto']}~~ — sin stock, no va.")
                continue
            pedido = fmt_cant(it["cantidad_disponible"] if it["stock"] == "parcial" else it["cantidad"], it["unidad"])
            nota = f" ({it['nota']})" if v(it["nota"]) else ""
            kilos[int(it["id"])] = st.number_input(
                f"{it['producto']}{nota} (pidieron {pedido})", min_value=0.0, step=0.1,
                format="%.2f", value=None, placeholder="0,00", key=f"kg_{it['id']}")
        if st.button("Confirmar preparación", type="primary", key=f"prep_{r['id']}", width="stretch"):
            if any(not k for k in kilos.values()):
                st.error("Falta cargar los kilos de algún producto.")
                return
            for iid, k in kilos.items():
                ex("UPDATE pedido_items SET kilos_preparados = :k WHERE id = :i", k=float(k), i=iid)
            ex("""UPDATE pedidos SET estado = 'preparado', preparado_por = :u, preparado_en = :f
                  WHERE id = :i AND estado = 'confirmado'""", u=yo()["id"], f=ahora(), i=int(r["id"]))
            total = sum(kilos.values())
            log(r["id"], f"Pedido preparado ({fmt_kg(total)})")
            st.session_state["aviso"] = (f"Pedido #{r['id']} preparado ({fmt_kg(total)}). "
                                         "Ya le aparece a despacho.")
            st.rerun()


def tarjeta_preparacion(r):
    cabecera(r)
    if r["estado"] == "pendiente":
        confirmar_stock(r)
    elif r["estado"] == "confirmado":
        confirmar_preparacion(r)
    elif r["estado"] == "faltantes":
        st.caption("Esperando que el vendedor responda por los faltantes.")


def ir_a_dia(fecha):
    st.session_state["prep_vista"] = "pendientes"
    st.session_state["prep_estado"] = "todo"
    st.session_state["prep_dia"] = "atrasados" if fecha < date.today().isoformat() else fecha


def agenda_semanal():
    hoy = date.today()
    base = hoy - timedelta(days=hoy.weekday())

    def nombre_semana(n):
        lun = base + timedelta(weeks=n)
        return {-1: "Pasada", 0: "Esta semana", 1: "Próxima"}.get(n, "") + f" ({lun.day}/{lun.month})"

    sem = st.segmented_control("Semana", [-1, 0, 1, 2], default=0, key="ag_sem", format_func=lambda n: (
        nombre_semana(n) if n in (-1, 0, 1) else f"{(base + timedelta(weeks=n)).day}/{(base + timedelta(weeks=n)).month}"),
        label_visibility="collapsed")
    sem = 0 if sem is None else sem
    lunes = base + timedelta(weeks=sem)
    domingo = lunes + timedelta(days=6)

    df = pedidos("p.fecha_entrega BETWEEN :d AND :h AND p.estado != 'cancelado'",
                 d=lunes.isoformat(), h=domingo.isoformat())
    kilos = q("""SELECT p.fecha_entrega, i.unidad, SUM(i.cantidad) AS total FROM pedido_items i
                 JOIN pedidos p ON p.id = i.pedido_id
                 WHERE p.fecha_entrega BETWEEN :d AND :h AND p.estado != 'cancelado'
                 GROUP BY p.fecha_entrega, i.unidad""", d=lunes.isoformat(), h=domingo.isoformat())

    st.markdown('<div class="leyenda"><span class="tag pendiente">Confirmar stock</span>'
                '<span class="tag faltantes">Con faltantes</span><span class="tag confirmado">Preparar</span>'
                '<span class="tag preparado">Preparado</span><span class="tag despachado">Ya salió</span></div>',
                unsafe_allow_html=True)
    filas = []
    dias_con_trabajo = []
    for i in range(7):
        d = lunes + timedelta(days=i)
        iso = d.isoformat()
        del_dia = df[df["fecha_entrega"] == iso]
        if i == 6 and del_dia.empty:
            continue  # el domingo solo aparece si tiene pedidos
        if del_dia.empty:
            contenido = '<div class="kg">Sin pedidos</div>'
        else:
            tags = "".join(f'<span class="tag {r.estado}">{esc(r.cliente)}</span>'
                           for r in del_dia.sort_values("estado").itertuples())
            k = kilos[kilos["fecha_entrega"] == iso]
            partes = []
            for unidad, etiqueta in (("kg", "kg"), ("unidades", "unidades")):
                tot = k.loc[k["unidad"] == unidad, "total"].sum()
                if tot:
                    partes.append(fmt_cant(tot, "kg") if unidad == "kg" else f"{int(round(tot))} {etiqueta}")
            n = len(del_dia)
            contenido = (f'{tags}<div class="kg">{n} pedido{"s" if n != 1 else ""}'
                         + (f", {' y '.join(partes)} en total" if partes else "") + "</div>")
            if del_dia["estado"].isin(["pendiente", "confirmado"]).any():
                dias_con_trabajo.append(iso)
        filas.append(f'<div class="agdia{" hoy" if d == hoy else ""}"><div class="dl">{DIAS_LARGO[i][:3]} {d.day}'
                     f'<small>{"hoy" if d == hoy else MESES[d.month-1]}</small></div><div class="tags">{contenido}</div></div>')
    st.markdown(f'<div class="agenda">{"".join(filas)}</div>', unsafe_allow_html=True)

    if dias_con_trabajo:
        st.caption("Tocá un día para confirmar o preparar sus pedidos:")
        cols = st.columns(min(len(dias_con_trabajo), 4))
        for j, iso in enumerate(dias_con_trabajo):
            d = datetime.strptime(iso, "%Y-%m-%d").date()
            cols[j % len(cols)].button(f"{DIAS_LARGO[d.weekday()]} {d.day}", key=f"ag_{iso}", width="stretch",
                                       on_click=ir_a_dia, args=(iso,))


def pagina_preparacion():
    vista = st.segmented_control("Vista", ["pendientes", "semana", "historial"], default="pendientes",
                                 key="prep_vista",
                                 format_func={"pendientes": "Para trabajar", "semana": "Semana",
                                              "historial": "Historial"}.get,
                                 label_visibility="collapsed") or "pendientes"
    if vista == "historial":
        historial_preparados()
        return
    if vista == "semana":
        agenda_semanal()
        return

    df = pedidos("p.estado IN ('pendiente','confirmado','faltantes')")
    n_conf = int((df["estado"] == "pendiente").sum())
    n_prep = int((df["estado"] == "confirmado").sum())
    st.markdown(f'<div class="stats"><div class="stat"><b>{n_conf}</b><span>Por confirmar stock</span></div>'
                f'<div class="stat"><b>{n_prep}</b><span>Por preparar</span></div></div>', unsafe_allow_html=True)

    if df.empty:
        vacio("No hay pedidos para trabajar. Los que carguen los vendedores aparecen acá.")
        return

    estado = st.segmented_control("Mostrar", ["todo", "pendiente", "confirmado"], default="todo", key="prep_estado",
                                  format_func={"todo": "Todo", "pendiente": "Por confirmar",
                                               "confirmado": "Por preparar"}.get) or "todo"
    if estado != "todo":
        df = df[df["estado"] == estado]
    df = filtro_dias(df, "prep_dia")
    if df.empty:
        vacio("No hay pedidos con ese filtro.")
        return
    por_dia(df, tarjeta_preparacion)


def historial_preparados():
    c1, c2 = st.columns(2)
    desde = c1.date_input("Preparados desde", value=date.today() - timedelta(days=7), format="DD/MM/YYYY", key="hp_d")
    hasta = c2.date_input("hasta", value=date.today(), format="DD/MM/YYYY", key="hp_h")
    df = q(f"""{PEDIDOS_SQL}
               WHERE p.preparado_en IS NOT NULL AND substr(p.preparado_en, 1, 10) BETWEEN :d AND :h
               ORDER BY p.preparado_en DESC""", d=desde.isoformat(), h=hasta.isoformat())
    if df.empty:
        vacio("No hay pedidos preparados en esas fechas.")
        return
    preparo = q("SELECT id, nombre FROM usuarios").set_index("id")["nombre"].to_dict()
    st.caption(f"{len(df)} pedidos preparados.")
    st.dataframe(pd.DataFrame({
        "Nº": df["id"], "Cliente": df["cliente"], "Base": df["base"].fillna(""),
        "Entrega": df["fecha_entrega"].map(fecha_corta), "Preparado": df["preparado_en"].map(fmt_fecha),
        "Preparó": df["preparado_por"].map(lambda x: preparo.get(int(x), "") if v(x) is not None else ""),
        "Estado": df["estado"].map(ESTADOS),
    }), hide_index=True, width="stretch")
    nro = st.selectbox("Ver un pedido", df["id"].tolist(), index=None, placeholder="Elegí el número", key="hp_ver")
    if nro is not None:
        r = df[df["id"] == nro].iloc[0]
        cabecera(r)
        tabla_items(items(nro))


# ----------------------------------------------------------------------------
# Despacho
# ----------------------------------------------------------------------------
def pagina_despacho():
    vista = st.segmented_control("Vista", ["salidas", "tablero"], default="salidas", key="desp_vista",
                                 format_func={"salidas": "Para despachar", "tablero": "Tablero de la semana"}.get,
                                 label_visibility="collapsed") or "salidas"
    if vista == "tablero":
        desde = date.today() - timedelta(days=date.today().weekday())
        df = pedidos("p.fecha_entrega BETWEEN :d AND :h AND p.estado != 'cancelado'",
                     d=(desde - timedelta(days=7)).isoformat(), h=(desde + timedelta(days=13)).isoformat())
        tablero(df)
        st.caption("Pedidos con entrega entre la semana pasada y la que viene. Borde rojo: atrasado.")
        return
    st.caption("Hacé el remito en Infoki con los kilos que cargó preparación y marcá cuando el pedido sale.")
    choferes = q("SELECT id, nombre FROM usuarios WHERE activo = 1 AND roles LIKE '%chofer%' ORDER BY nombre")
    op_ch = {int(r.id): r.nombre for r in choferes.itertuples()}
    vehiculos = q("SELECT id, nombre FROM vehiculos WHERE activo = 1 ORDER BY nombre")
    op_ve = {int(r.id): r.nombre for r in vehiculos.itertuples()}
    if not op_ch:
        st.warning("No hay choferes cargados. El administrador tiene que crearlos en Usuarios con la función Chofer.")

    listos = pedidos("p.estado = 'preparado'")
    seccion("Preparados, listos para salir", len(listos))
    if listos.empty:
        vacio("No hay pedidos para despachar. Aparecen acá cuando preparación confirma que están armados.")
    listos = filtro_dias(listos, "desp_dia")

    def tarjeta_despacho(r):
        with st.container():
            cabecera(r)
            tabla_items(items(r["id"]), con_stock=False)
            if es_retiro(r):
                if st.button("Retiró el cliente", key=f"ret_{r['id']}", type="primary", width="stretch"):
                    ahora_ = ahora()
                    ex("""UPDATE pedidos SET estado = 'entregado', despacho_id = :u, despachado_en = :f,
                          entregado_en = :f WHERE id = :i AND estado = 'preparado'""",
                       u=yo()["id"], f=ahora_, i=int(r["id"]))
                    log(r["id"], "Retirado por el cliente")
                    st.session_state["aviso"] = f"Pedido #{r['id']}: retirado por el cliente."
                    st.rerun()
                return
            # Propone el último chofer y vehículo usados, para no elegirlos de nuevo en cada pedido
            ult_ch, ult_ve = st.session_state.get("_ult_ch"), st.session_state.get("_ult_ve")
            c1, c2 = st.columns(2)
            ch = c1.selectbox("Chofer", list(op_ch), format_func=op_ch.get,
                              index=list(op_ch).index(ult_ch) if ult_ch in op_ch else None,
                              placeholder="Elegí el chofer", key=f"ch_{r['id']}")
            ve = c2.selectbox("Vehículo", list(op_ve), format_func=op_ve.get,
                              index=list(op_ve).index(ult_ve) if ult_ve in op_ve else None,
                              placeholder="Elegí el vehículo", key=f"ve_{r['id']}")
            if st.button("Marcar salida", key=f"sal_{r['id']}", type="primary", width="stretch"):
                faltan = [x for x, val in (("el chofer", ch), ("el vehículo", ve)) if val is None]
                if faltan:
                    st.error("Para marcar la salida elegí " + " y ".join(faltan) + ".")
                else:
                    ultimo = q("SELECT COALESCE(MAX(orden_ruta), 0) AS m FROM pedidos WHERE chofer_id = :c "
                               "AND estado = 'despachado'", c=ch)["m"].iloc[0]
                    ex("""UPDATE pedidos SET estado = 'despachado', despacho_id = :u, despachado_en = :f,
                          chofer_id = :c, vehiculo_id = :ve, orden_ruta = :o WHERE id = :i AND estado = 'preparado'""",
                       u=yo()["id"], f=ahora(), c=ch, ve=ve, o=int(ultimo or 0) + 1, i=int(r["id"]))
                    log(r["id"], f"Despachado con {op_ch[ch]} en {op_ve[ve]}")
                    st.session_state["_ult_ch"], st.session_state["_ult_ve"] = ch, ve
                    st.session_state["aviso"] = f"Pedido #{r['id']} salió con {op_ch[ch]} en {op_ve[ve]}."
                    st.rerun()

    if not listos.empty:
        por_dia(listos, tarjeta_despacho)

    hoy = date.today().isoformat()
    sal = pedidos("p.estado IN ('despachado','entregado') AND substr(p.despachado_en, 1, 10) = :h",
                  orden="p.despachado_en DESC", h=hoy)
    if not sal.empty:
        seccion("Salieron hoy", len(sal))
        st.dataframe(pd.DataFrame({
            "Nº": sal["id"], "Cliente": sal["cliente"],
            "Kilos": sal["id"].map(lambda i: fmt_kg(kilos_preparados(items(i)))),
            "Chofer": sal["chofer"].fillna("Retiró el cliente"),
            "Vehículo": sal["vehiculo"].fillna("—"),
            "Salió": sal["despachado_en"].str[11:], "Estado": sal["estado"].map(ESTADOS),
        }), hide_index=True, width="stretch")


# ----------------------------------------------------------------------------
# Chofer
# ----------------------------------------------------------------------------
def pagina_chofer():
    yo_id = yo()["id"]
    es_admin = "admin" in yo()["roles"]
    filtro = " AND COALESCE(p.modalidad, 'envio') = 'envio'" + ("" if es_admin else " AND p.chofer_id = :c")
    hoy = date.today().isoformat()
    pend = pedidos("p.estado = 'despachado'" + filtro, orden="COALESCE(p.orden_ruta, p.id), p.id", c=yo_id)
    hechos = pedidos("p.estado = 'entregado' AND substr(p.entregado_en, 1, 10) = :h" + filtro,
                     orden="p.entregado_en", c=yo_id, h=hoy)
    total = len(pend) + len(hechos)

    if total == 0:
        vacio("No tenés entregas para hoy. Cuando despacho te asigne un pedido, aparece acá.")
        return

    vehiculos = ", ".join(sorted(set(x for x in pd.concat([pend["vehiculo"], hechos["vehiculo"]]) if v(x))))
    st.markdown(f'<div class="ruta-top"><b>Hoja de ruta{(", " + html.escape(vehiculos)) if vehiculos else ""}</b>'
                f'<span>{len(hechos)} de {total} entregados</span></div>'
                f'<div class="barra-ruta"><div style="width:{round(100 * len(hechos) / total)}%"></div></div>',
                unsafe_allow_html=True)

    # Paradas ya entregadas (tachadas)
    for i, r in enumerate(hechos.itertuples(), start=1):
        st.markdown(f'<div class="parada hecha"><div class="num">✓</div><div><div class="cli">{esc(r.cliente)}</div>'
                    f'<div class="dir">Entregado a las {esc(r.entregado_en[11:])}</div></div></div>',
                    unsafe_allow_html=True)

    if pend.empty:
        st.success("¡Listo! Entregaste todos los pedidos de hoy.")
        return

    ids = [int(x) for x in pend["id"]]
    for pos, (_, r) in enumerate(pend.iterrows()):
        numero = len(hechos) + pos + 1
        dir_ = ", ".join(x for x in [v(r["direccion"]), v(r["localidad"])] if x)
        actual = pos == 0
        nota = f'<div class="nota">{esc(r["observaciones"])}</div>' if actual and v(r["observaciones"]) else ""
        nro_ped = "" if actual else f" — pedido #{r['id']}"
        st.markdown(f'<div class="parada{" actual" if actual else ""}"><div class="num">{numero}</div><div>'
                    f'<div class="cli">{esc(r["cliente"])}</div><div class="dir">{html.escape(dir_) or "Sin dirección"}'
                    f'{nro_ped}</div>{nota}</div></div>',
                    unsafe_allow_html=True)
        if actual:
            c1, c2 = st.columns(2)
            mapa = link_mapa(r)
            if mapa:
                c1.link_button("Cómo llegar", mapa, icon=":material/near_me:", width="stretch")
            if v(r["telefono"]):
                tel = "".join(ch for ch in str(r["telefono"]) if ch.isdigit() or ch == "+")
                c2.link_button(f"Llamar {r['telefono']}", f"tel:{tel}", icon=":material/call:", width="stretch")
            with st.expander(f"Ver productos del pedido #{r['id']}"):
                tabla_items(items(r["id"]))
            obs = st.text_input("Comentario (opcional)", key=f"eobs_{r['id']}",
                                placeholder="ej.: recibió Juan, faltó cobrar…")
            if st.button("Marcar entregado", key=f"ent_{r['id']}", type="primary", width="stretch"):
                ex("UPDATE pedidos SET estado = 'entregado', entregado_en = :f, entrega_obs = :o WHERE id = :i",
                   f=ahora(), o=obs.strip(), i=int(r["id"]))
                log(r["id"], "Entregado" + (f" — {obs.strip()}" if obs.strip() else ""))
                st.rerun()
        else:
            if st.button("Ir antes a esta parada", key=f"subir_{r['id']}", icon=":material/arrow_upward:",
                         type="tertiary"):
                nuevo = ids[:]
                j = nuevo.index(int(r["id"]))
                nuevo[j - 1], nuevo[j] = nuevo[j], nuevo[j - 1]
                for orden, pid in enumerate(nuevo, start=1):
                    ex("UPDATE pedidos SET orden_ruta = :o WHERE id = :i", o=orden, i=pid)
                st.rerun()


# ----------------------------------------------------------------------------
# Administración
# ----------------------------------------------------------------------------
COLUMNAS_TABLERO = [("Stock", ["pendiente", "faltantes"]), ("Preparar", ["confirmado"]),
                    ("Preparado", ["preparado"]), ("En viaje", ["despachado"]), ("Entregado", ["entregado"])]


def tablero(df):
    hoy = date.today().isoformat()
    cols = []
    for titulo, estados in COLUMNAS_TABLERO:
        sub = df[df["estado"].isin(estados)].sort_values(["fecha_entrega", "id"])
        fichas = []
        for r in sub.itertuples():
            atrasada = r.estado not in ("entregado",) and r.fecha_entrega < hoy
            extra = ""
            if v(getattr(r, "modalidad", None)) == "retiro":
                extra = "<small>Retira el cliente</small><br>"
            if r.estado == "faltantes":
                extra = "<small>Con faltantes</small><br>"
            elif r.estado == "despachado" and v(r.chofer):
                extra = f"<small>{esc(r.chofer)}</small><br>"
            fichas.append(f'<div class="ficha {r.estado}{" atrasada" if atrasada else ""}"><b>{esc(r.cliente)}</b>'
                          f'{extra}<small>#{r.id}, {fecha_corta(r.fecha_entrega)}</small></div>')
        cols.append(f'<div class="columna"><div class="colh">{titulo}<span>{len(sub)}</span></div>{"".join(fichas)}</div>')
    st.markdown(f'<div class="tablero">{"".join(cols)}</div>', unsafe_allow_html=True)


def pagina_todos():
    vista = st.segmented_control("Vista", ["tablero", "lista"], default="tablero", key="todos_vista",
                                 format_func={"tablero": "Tablero", "lista": "Lista"}.get,
                                 label_visibility="collapsed") or "tablero"
    c1, c2 = st.columns(2)
    desde = c1.date_input("Entrega desde", value=date.today() - timedelta(days=7), format="DD/MM/YYYY")
    hasta = c2.date_input("Entrega hasta", value=date.today() + timedelta(days=7), format="DD/MM/YYYY")
    df = pedidos("p.fecha_entrega BETWEEN :d AND :h", orden="p.fecha_entrega, p.id",
                 d=desde.isoformat(), h=hasta.isoformat())
    if vista == "tablero":
        tablero(df[df["estado"] != "cancelado"])
        st.caption("Las fichas con borde rojo están atrasadas: su fecha de entrega ya pasó.")
    else:
        estados = st.multiselect("Estado", list(ESTADOS), format_func=ESTADOS.get,
                                 default=[e for e in ESTADOS if e not in ("entregado", "cancelado")])
        if estados:
            df = df[df["estado"].isin(estados)]

    if df.empty:
        st.caption("No hay pedidos con esos filtros.")
        return
    if vista == "lista":
        st.dataframe(pd.DataFrame({
            "Nº": df["id"], "Cliente": df["cliente"], "Vendedor": df["vendedor"],
            "Entrega": df["fecha_entrega"].map(fmt_fecha), "Estado": df["estado"].map(ESTADOS),
            "Chofer": df["chofer"].fillna(""), "Vehículo": df["vehiculo"].fillna(""),
            "Cargado": df["fecha_carga"].map(fmt_fecha),
        }), hide_index=True, width="stretch")

    nro = st.selectbox("Ver detalle del pedido Nº", df["id"].tolist(), index=None, placeholder="Elegí un número")
    if nro is not None:
        r = df[df["id"] == nro].iloc[0]
        with st.container(border=True):
            cabecera(r)
            tabla_items(items(nro))
            if v(r["entrega_obs"]):
                st.caption(f"Comentario de entrega: {r['entrega_obs']}")
            hist = q("""SELECT h.fecha, u.nombre AS usuario, h.accion FROM historial h
                        LEFT JOIN usuarios u ON u.id = h.usuario_id WHERE h.pedido_id = :p ORDER BY h.id""",
                     p=int(nro))
            st.markdown("**Historial**")
            for h in hist.itertuples():
                st.caption(f"{fmt_fecha(h.fecha)} · {h.usuario or ''} · {h.accion}")
            if r["estado"] not in ("entregado", "cancelado"):
                if st.button("Cancelar este pedido"):
                    ex("UPDATE pedidos SET estado = 'cancelado' WHERE id = :i", i=int(nro))
                    log(nro, "Cancelado por administración")
                    st.rerun()


def pagina_usuarios():
    df = q("SELECT id, usuario, nombre, roles, activo FROM usuarios ORDER BY nombre")
    st.dataframe(pd.DataFrame({
        "Usuario": df["usuario"], "Nombre": df["nombre"],
        "Funciones": df["roles"].map(lambda s: ", ".join(ROLES.get(x, x) for x in s.split(","))),
        "Activo": df["activo"].map({1: "Sí", 0: "No"}),
    }), hide_index=True, width="stretch")

    with st.expander("➕ Nuevo usuario"):
        with st.form("nuevo_usuario", clear_on_submit=True):
            u = st.text_input("Usuario (para ingresar)", placeholder="ej.: yamila")
            n = st.text_input("Nombre y apellido")
            c = st.text_input("Contraseña inicial", type="password")
            r = st.multiselect("Funciones", list(ROLES), format_func=ROLES.get)
            if st.form_submit_button("Crear"):
                if not u or not n or len(c) < 6 or not r:
                    st.error("Completá todo (contraseña de 6 caracteres o más y al menos una función).")
                elif not q("SELECT id FROM usuarios WHERE usuario = :u", u=u.strip().lower()).empty:
                    st.error("Ese usuario ya existe.")
                else:
                    ex("INSERT INTO usuarios (usuario, nombre, clave, roles) VALUES (:u, :n, :c, :r)",
                       u=u.strip().lower(), n=n.strip(), c=hash_clave(c), r=",".join(r))
                    st.rerun()

    with st.expander("✏️ Modificar usuario"):
        op = {int(x.id): f"{x.nombre} ({x.usuario})" for x in df.itertuples()}
        uid = st.selectbox("Usuario", list(op), format_func=op.get, index=None)
        if uid is not None:
            fila = df[df["id"] == uid].iloc[0]
            with st.form(f"edit_u_{uid}"):
                n = st.text_input("Nombre", value=fila["nombre"])
                r = st.multiselect("Funciones", list(ROLES), format_func=ROLES.get,
                                   default=[x for x in fila["roles"].split(",") if x in ROLES])
                act = st.checkbox("Activo", value=bool(fila["activo"]))
                c = st.text_input("Nueva contraseña (dejar vacío para no cambiar)", type="password")
                if st.form_submit_button("Guardar"):
                    if not r:
                        st.error("Tiene que tener al menos una función.")
                    elif c and len(c) < 6:
                        st.error("La contraseña debe tener al menos 6 caracteres.")
                    elif uid == yo()["id"] and ("admin" not in r or not act):
                        st.error("No podés quitarte a vos mismo el acceso de administrador.")
                    else:
                        ex("UPDATE usuarios SET nombre = :n, roles = :r, activo = :a WHERE id = :i",
                           n=n.strip(), r=",".join(r), a=int(act), i=uid)
                        if c:
                            ex("UPDATE usuarios SET clave = :c WHERE id = :i", c=hash_clave(c), i=uid)
                        st.success("Guardado.")
                        st.rerun()

    seccion_vehiculos()


def seccion_vehiculos():
    seccion("Vehículos")
    df = q("SELECT id, nombre, activo FROM vehiculos ORDER BY nombre")
    st.caption("Destildá «Activo» para que un vehículo no aparezca en Despacho (por ejemplo, si está en el taller).")
    ed = st.data_editor(df.assign(activo=df["activo"].astype(bool)), hide_index=True, width="stretch",
                        disabled=["id"], key="ed_vehiculos",
                        column_config={"id": None, "nombre": "Vehículo", "activo": "Activo"})
    c1, c2 = st.columns([3, 2])
    nuevo = c1.text_input("Agregar vehículo", placeholder="ej.: Renault Kangoo", label_visibility="collapsed")
    if c2.button("Agregar vehículo", width="stretch") and nuevo.strip():
        ex("INSERT INTO vehiculos (nombre) VALUES (:n)", n=nuevo.strip())
        st.rerun()
    if st.button("Guardar cambios de vehículos"):
        for _, r in ed.iterrows():
            if v(r["nombre"]):
                ex("UPDATE vehiculos SET nombre = :n, activo = :a WHERE id = :i",
                   n=r["nombre"], a=int(bool(r["activo"])), i=int(r["id"]))
        st.session_state["aviso"] = "Vehículos guardados."
        st.rerun()


def importar_excel(tabla, campos_req, campos_opc):
    """Importa filas desde un Excel/CSV dejando elegir qué columna es cada dato."""
    arch = st.file_uploader("Archivo Excel o CSV", type=["xlsx", "xls", "csv"], key=f"up_{tabla}")
    if not arch:
        return
    try:
        df = pd.read_csv(arch, sep=None, engine="python") if arch.name.lower().endswith(".csv") else pd.read_excel(arch)
    except Exception as e:
        st.error(f"No pude leer el archivo: {e}")
        return
    st.caption(f"{len(df)} filas. Vista previa:")
    st.dataframe(df.head(5), width="stretch")
    cols = ["—"] + [str(c) for c in df.columns]
    df.columns = [str(c) for c in df.columns]
    eleccion = {}
    for campo, etiqueta in {**campos_req, **campos_opc}.items():
        palabras = [w.lower() for w in etiqueta.replace("/", " ").split() if len(w) > 3]
        guess = next((c for c in cols[1:] if any(w[:5] in c.lower() for w in palabras)), "—")
        eleccion[campo] = st.selectbox(f"Columna de «{etiqueta}»", cols, index=cols.index(guess), key=f"col_{tabla}_{campo}")
    if st.button("Importar", type="primary", key=f"imp_{tabla}"):
        if any(eleccion[c] == "—" for c in campos_req):
            st.error("Elegí la columna de los datos obligatorios.")
            return
        existentes = set(q(f"SELECT LOWER(nombre) AS n FROM {tabla}")["n"])
        nuevos, repetidos = 0, 0
        with engine().begin() as c:
            for _, fila in df.iterrows():
                datos = {}
                for campo, col in eleccion.items():
                    v = fila[col] if col != "—" else None
                    if v is not None and pd.isna(v):
                        v = None
                    if isinstance(v, float) and v.is_integer():
                        v = int(v)
                    datos[campo] = str(v).strip() if v is not None else None
                if not datos["nombre"]:
                    continue
                if "base" in datos and datos["base"]:
                    datos["base"] = "DB3" if "3" in datos["base"] else ("DB4" if "4" in datos["base"] else None)
                if datos["nombre"].lower() in existentes:
                    repetidos += 1
                    continue
                existentes.add(datos["nombre"].lower())
                campos = ", ".join(datos)
                c.execute(text(f"INSERT INTO {tabla} ({campos}) VALUES ({', '.join(':' + k for k in datos)})"), datos)
                nuevos += 1
        st.success(f"Importados {nuevos}. Ya existían {repetidos}.")


def pagina_clientes():
    df = q("SELECT * FROM clientes ORDER BY nombre")
    vend = q("SELECT id, nombre FROM usuarios WHERE roles LIKE '%vendedor%' ORDER BY nombre")
    nom_vend = {int(x.id): x.nombre for x in vend.itertuples()}
    id_vend = {n: i for i, n in nom_vend.items()}
    SIN = "Sin asignar"
    df["vendedor"] = df["vendedor_id"].map(lambda x: nom_vend.get(int(x), SIN) if v(x) is not None else SIN)

    c1, c2 = st.columns(2)
    buscar = c1.text_input("Buscar", placeholder="nombre o localidad")
    filtro_v = c2.selectbox("Vendedor", ["Todos", SIN] + list(nom_vend.values()))
    vista = df
    if buscar:
        b = buscar.lower()
        vista = vista[vista["nombre"].str.lower().str.contains(b, na=False)
                      | vista["localidad"].fillna("").str.lower().str.contains(b)]
    if filtro_v != "Todos":
        vista = vista[vista["vendedor"] == filtro_v]
    sin_asignar = int((df["vendedor"] == SIN).sum())
    if sin_asignar:
        st.warning(f"Hay {sin_asignar} clientes sin vendedor: ningún vendedor los ve al cargar pedidos. "
                   "Asignalos en la columna «Vendedor».")
    st.caption("Cada vendedor ve solo sus clientes. Podés corregir los datos directamente en la tabla. "
               "«Ubicación» es un link de Google Maps (opcional). Destildá «Activo» para que no aparezca al cargar pedidos.")
    ed = st.data_editor(
        vista[["id", "nombre", "vendedor", "base", "razon_social", "telefono", "direccion", "localidad", "ubicacion",
               "activo"]].assign(activo=vista["activo"].astype(bool)),
        hide_index=True, width="stretch", disabled=["id"], key="ed_clientes",
        column_config={"id": None, "nombre": "Nombre",
                       "vendedor": st.column_config.SelectboxColumn("Vendedor", options=[SIN] + list(nom_vend.values()),
                                                                    required=True),
                       "base": st.column_config.SelectboxColumn("Base", options=BASES),
                       "razon_social": "Razón social", "telefono": "Contacto", "direccion": "Dirección",
                       "localidad": "Localidad", "ubicacion": st.column_config.LinkColumn("Ubicación"),
                       "activo": "Activo"})
    if st.button("Guardar cambios", key="g_cli"):
        for _, r in ed.iterrows():
            if not v(r["nombre"]):
                continue
            ex("""UPDATE clientes SET nombre = :n, base = :b, razon_social = :rs, direccion = :d, localidad = :l,
                  telefono = :t, ubicacion = :u, activo = :a, vendedor_id = :ve WHERE id = :i""",
               n=v(r["nombre"]), b=v(r["base"]), rs=v(r["razon_social"]), d=v(r["direccion"]), l=v(r["localidad"]),
               t=v(r["telefono"]), u=v(r["ubicacion"]), a=int(bool(r["activo"])),
               ve=id_vend.get(r["vendedor"]), i=int(r["id"]))
        st.session_state["aviso"] = "Clientes guardados."
        st.rerun()

    if nom_vend and not vista.empty:
        with st.expander(f"Asignar los {len(vista)} clientes de la tabla a un vendedor"):
            st.caption("Usá la búsqueda o el filtro de arriba para dejar en la tabla solo los clientes que querés asignar.")
            a_quien = st.selectbox("Vendedor", list(nom_vend), format_func=nom_vend.get, key="asig_vend")
            if st.button("Asignar", key="asig_ok"):
                ids = ",".join(str(int(x)) for x in vista["id"])
                ex(f"UPDATE clientes SET vendedor_id = :ve WHERE id IN ({ids})", ve=a_quien)
                st.session_state["aviso"] = f"{len(vista)} clientes asignados a {nom_vend[a_quien]}."
                st.rerun()

    with st.expander("Dar de alta un cliente"):
        if form_alta_cliente("adm"):
            st.session_state["aviso"] = "Cliente guardado."
            st.rerun()

    with st.expander("📥 Importar clientes desde Excel"):
        importar_excel("clientes", {"nombre": "Nombre / Razón social"},
                       {"razon_social": "Razón social", "base": "Base", "direccion": "Dirección",
                        "localidad": "Localidad", "telefono": "Teléfono"})


def leer_lista_infoki(arch):
    """Lee la 'Lista de Precios' exportada de Infoki.
    Formato: encabezado con 'Lista de Precio:' y la base (ej. 'DB 4'); bloques 'RUBRO:' / 'SUBRUBRO:' /
    fila de títulos 'Código | Nombre | Precio S/IVA | | Precio C/ IVA' y debajo los productos.
    Devuelve (DataFrame codigo/nombre/rubro/subrubro, base, número de lista). Los precios se ignoran."""
    crudo = pd.read_excel(arch, header=None, dtype=object)
    base, lista = None, None
    rubro, subrubro = None, None
    filas = []
    for _, r in crudo.iterrows():
        celdas = [v(x) for x in r.tolist()]
        a = str(celdas[0]).strip() if celdas[0] is not None else ""
        b = str(celdas[1]).strip() if len(celdas) > 1 and celdas[1] is not None else ""
        texto_fila = " ".join(str(x) for x in celdas if x is not None)
        if "Lista de Precio" in texto_fila:
            nums = [x for x in celdas if isinstance(x, (int, float))]
            lista = str(int(nums[-1])) if nums else None
            continue
        if a.upper().replace(" ", "") in ("DB3", "DB4"):
            base = "DB3" if "3" in a else "DB4"
            continue
        if a.upper().startswith("RUBRO"):
            rubro = b.capitalize() if b else None
            subrubro = None
            continue
        if a.upper().startswith("SUBRUBRO"):
            subrubro = b.capitalize() if b else None
            continue
        codigo = a[:-2] if a.endswith(".0") else a
        if codigo.isdigit() and b:
            filas.append({"codigo": codigo, "nombre": b, "rubro": rubro, "subrubro": subrubro})
    df = pd.DataFrame(filas, columns=["codigo", "nombre", "rubro", "subrubro"]).drop_duplicates("codigo")
    return df, base, lista


def importar_lista_infoki():
    st.caption("Subí la Lista de Precios tal como la exporta Infoki. Se toman código, nombre y rubro; "
               "los precios no se usan. Si el producto ya existe (mismo código), se actualiza su nombre y rubro.")
    arch = st.file_uploader("Lista de precios de Infoki (.xlsx)", type=["xlsx", "xls"], key="up_infoki")
    if not arch:
        return
    try:
        lista, base, nro = leer_lista_infoki(arch)
    except Exception as e:
        st.error(f"No pude leer el archivo. Revisá que sea la Lista de Precios de Infoki. Detalle: {e}")
        return
    if lista.empty:
        st.error("No encontré productos en el archivo. Revisá que sea la Lista de Precios de Infoki.")
        return
    existentes = q("SELECT id, codigo FROM productos")
    cod_exist = set(existentes["codigo"].dropna().astype(str))
    nuevos = lista[~lista["codigo"].isin(cod_exist)]
    st.success(f"Encontré {len(lista)} productos" + (f" de la lista {nro}" if nro else "")
               + (f" ({base})" if base else "") + f": {len(nuevos)} nuevos y {len(lista) - len(nuevos)} que ya estaban.")
    resumen = lista.groupby("rubro", dropna=False).size().reset_index(name="Productos")
    resumen["rubro"] = resumen["rubro"].fillna("Sin rubro")
    st.dataframe(resumen.rename(columns={"rubro": "Rubro"}), hide_index=True, width="stretch")
    with st.expander("Ver los productos del archivo"):
        st.dataframe(lista.rename(columns={"codigo": "Código", "nombre": "Nombre", "rubro": "Rubro",
                                           "subrubro": "Subrubro"}).dropna(axis=1, how="all"),
                     hide_index=True, width="stretch")
    desactivar = st.checkbox("Desactivar los productos que no están en esta lista",
                             help="Sirve para dejar en la app solo lo que se vende por mayor.")
    if st.button("Importar productos", type="primary", key="imp_infoki"):
        with engine().begin() as c:
            for p in lista.itertuples():
                if p.codigo in cod_exist:
                    c.execute(text("UPDATE productos SET nombre = :n, rubro = :r, activo = 1 WHERE codigo = :c"),
                              {"n": p.nombre, "r": p.rubro, "c": p.codigo})
                else:
                    c.execute(text("INSERT INTO productos (codigo, nombre, rubro) VALUES (:c, :n, :r)"),
                              {"c": p.codigo, "n": p.nombre, "r": p.rubro})
            if desactivar:
                cods = list(lista["codigo"])
                todos = q("SELECT id, codigo FROM productos")
                fuera = [int(x.id) for x in todos.itertuples() if str(x.codigo) not in cods]
                for pid in fuera:
                    c.execute(text("UPDATE productos SET activo = 0 WHERE id = :i"), {"i": pid})
        st.session_state["aviso"] = f"Listo: {len(nuevos)} productos nuevos y {len(lista) - len(nuevos)} actualizados."
        st.rerun()


def pagina_productos():
    df = q("SELECT * FROM productos ORDER BY nombre")
    st.caption(f"{len(df)} productos · {int(df['activo'].sum()) if not df.empty else 0} activos. "
               "Solo los activos aparecen al cargar pedidos: destildá los que no se venden por mayor.")
    c1, c2 = st.columns(2)
    buscar = c1.text_input("Buscar", placeholder="nombre, código o rubro")
    rubros = sorted(x for x in df["rubro"].dropna().unique()) if not df.empty else []
    rubro = c2.selectbox("Rubro", ["Todos"] + rubros)
    vista = df
    if buscar:
        b = buscar.lower()
        vista = vista[vista["nombre"].str.lower().str.contains(b, na=False)
                      | vista["codigo"].fillna("").str.lower().str.contains(b)
                      | vista["rubro"].fillna("").str.lower().str.contains(b)]
    if rubro != "Todos":
        vista = vista[vista["rubro"] == rubro]

    ed = st.data_editor(
        vista[["id", "codigo", "nombre", "rubro", "activo"]].fillna({"codigo": "", "rubro": ""})
        .assign(activo=vista["activo"].astype(bool)),
        hide_index=True, width="stretch", disabled=["id"], key="ed_prod",
        column_config={"id": None, "codigo": "Código", "nombre": "Producto", "rubro": "Rubro", "activo": "Activo"})
    c1, c2, c3 = st.columns(3)
    if c1.button("Guardar cambios", key="g_prod"):
        for _, r in ed.iterrows():
            if not v(r["nombre"]):
                continue
            ex("UPDATE productos SET codigo = :c, nombre = :n, rubro = :r, activo = :a WHERE id = :i",
               c=v(r["codigo"]), n=v(r["nombre"]), r=v(r["rubro"]), a=int(bool(r["activo"])), i=int(r["id"]))
        st.success("Guardado.")
        st.rerun()
    ids = [int(x) for x in vista["id"]]
    if c2.button("Activar los filtrados", disabled=not ids):
        ex(f"UPDATE productos SET activo = 1 WHERE id IN ({','.join(map(str, ids))})")
        st.rerun()
    if c3.button("Desactivar los filtrados", disabled=not ids):
        ex(f"UPDATE productos SET activo = 0 WHERE id IN ({','.join(map(str, ids))})")
        st.rerun()

    with st.expander("Agregar producto a mano"):
        with st.form("add_prod", clear_on_submit=True):
            cod = st.text_input("Código (opcional)")
            n = st.text_input("Nombre")
            r = st.text_input("Rubro (opcional)", placeholder="Vacuno, Porcino, Avícola…")
            if st.form_submit_button("Agregar") and n.strip():
                ex("INSERT INTO productos (codigo, nombre, rubro) VALUES (:c, :n, :r)",
                   c=cod.strip(), n=n.strip(), r=r.strip())
                st.rerun()

    with st.expander("Importar lista de precios de Infoki", expanded=df.empty):
        importar_lista_infoki()

    with st.expander("Importar desde otro Excel"):
        importar_excel("productos", {"nombre": "Nombre / Descripción"}, {"codigo": "Código", "rubro": "Rubro"})


# ----------------------------------------------------------------------------
# Navegación
# ----------------------------------------------------------------------------
def main():
    _ITEMS.clear()
    # Revisa la estructura de la base en cada sesión nueva (también al apretar F5).
    # Así, después de una actualización, las tablas o columnas nuevas se crean sin reiniciar la app.
    if not st.session_state.get("_base_lista"):
        try:
            preparar_base()
        except Exception as e:
            st.error("No se pudo conectar con la base de datos. Esperá un minuto y recargá la página (F5). "
                     "Si sigue pasando, avisale al administrador.")
            detalle = f"{type(e).__name__}: {getattr(e, 'orig', None) or e}"
            try:
                from sqlalchemy.engine import make_url
                clave = make_url(_db_url()).password
                if clave:
                    detalle = detalle.replace(clave, "****")
            except Exception:
                pass
            txt = detalle.lower()
            if "authentication" in txt or "password" in txt or "circuitbreaker" in txt:
                st.warning("La contraseña de la base de datos (en los Secrets) es incorrecta. "
                           "Corregila y esperá unos minutos antes de volver a entrar.")
            with st.expander("Detalle técnico (para el administrador)"):
                st.code(detalle[:1500])
            st.stop()
        st.session_state["_base_lista"] = True
    st.markdown(CSS, unsafe_allow_html=True)
    if "usuario" not in st.session_state:
        pantalla_acceso()
        return

    u = yo()
    es_admin = "admin" in u["roles"]

    # Todos los contadores del menú en una sola consulta
    abiertos = q("""SELECT estado, vendedor_id, chofer_id, COALESCE(modalidad, 'envio') AS modalidad,
                           COUNT(*) AS n FROM pedidos
                    WHERE estado IN ('pendiente','faltantes','confirmado','preparado','despachado')
                    GROUP BY estado, vendedor_id, chofer_id, COALESCE(modalidad, 'envio')""")

    def contar(estados, **filtro):
        sub = abiertos[abiertos["estado"].isin(estados)]
        for col, val in filtro.items():
            sub = sub[sub[col] == val]
        return int(sub["n"].sum())

    # (clave, nombre, función, pendientes)
    paginas = []
    if tiene("vendedor"):
        paginas += [("nuevo", "Nuevo pedido", pagina_nuevo_pedido, 0),
                    ("mis", "Mis pedidos", pagina_mis_pedidos,
                     contar(["faltantes"], vendedor_id=u["id"]))]
    if tiene("preparacion"):
        paginas += [("stock", "Preparación", pagina_preparacion, contar(["pendiente", "confirmado"]))]
    if tiene("despacho"):
        paginas += [("despacho", "Despacho", pagina_despacho, contar(["preparado"]))]
    if tiene("chofer"):
        filtro_ch = {"modalidad": "envio"} if es_admin else {"modalidad": "envio", "chofer_id": u["id"]}
        paginas += [("entregas", "Mis entregas", pagina_chofer, contar(["despachado"], **filtro_ch))]
    if es_admin:
        paginas += [("todos", "Todos los pedidos", pagina_todos, 0), ("usuarios", "Usuarios", pagina_usuarios, 0),
                    ("clientes", "Clientes", pagina_clientes, 0), ("productos", "Productos", pagina_productos, 0)]

    funciones = ", ".join(ROLES.get(r, r) for r in u["roles"])
    if es_admin:
        funciones += " · base online" if engine().dialect.name == "postgresql" else " · base local de esta PC"
    barra("Pedidos mayoristas", u["nombre"], funciones)

    claves = [p[0] for p in paginas]
    datos = {p[0]: p for p in paginas}
    ultima = st.session_state.get("_pagina", claves[0])
    if ultima not in claves:
        ultima = claves[0]
    elegida = st.pills("Menú", claves, default=ultima, key="menu", label_visibility="collapsed",
                       format_func=lambda k: datos[k][1] + (f"  {datos[k][3]}" if datos[k][3] else ""))
    if elegida is None:  # tocaron la opción ya elegida: se queda donde estaba
        elegida = ultima
    st.session_state["_pagina"] = elegida

    if "aviso" in st.session_state:
        st.success(st.session_state.pop("aviso"))
    if "preparacion" in u["roles"] or es_admin:
        mostrar_avisos_nuevos()
    datos[elegida][2]()

    if "preparacion" in u["roles"] or es_admin:
        vigilar_pedidos_nuevos()

    st.write("")
    if st.button("Cerrar sesión", type="tertiary"):
        st.session_state.clear()
        st.rerun()


main()
