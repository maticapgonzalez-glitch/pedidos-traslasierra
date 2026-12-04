# App de Pedidos Mayoristas — Traslasierra

## Cómo funciona

| Quién | Qué hace en la app |
|---|---|
| **Vendedor** | Carga el pedido: cliente, productos (en kg o unidades) y fecha de entrega. Solo ve sus propios pedidos. |
| **Preparación** (Yamila) | Confirma el stock de cada producto: *Hay*, *Parcial* o *No hay*. Si falta algo, el pedido vuelve al vendedor. |
| **Vendedor** | Si hay faltantes, habla con el cliente y elige *Seguir con lo que hay* o *Cancelar pedido*. |
| **Despacho** (Yamila / Benjamín) | Elige el chofer y toca **Salió**. El remito se sigue haciendo solo en Infoki. |
| **Chofer** | Ve sus entregas con la dirección y el botón de Google Maps, y toca **Entregado**. |
| **Administrador** | Ve todos los pedidos con su historial y maneja los usuarios, clientes y productos. |

No hay precios en ninguna parte de la app.

## Probarla en tu computadora (Windows)

1. Copiá la carpeta `pedidos` a `C:\Traslasierra\pedidos`.
2. Abrí una terminal en esa carpeta y ejecutá (una sola vez):
   `pip install -r requirements.txt`
3. Para abrirla:
   `streamlit run app.py`
4. La primera vez te pide crear el usuario **administrador**.
5. Desde el menú, en este orden:
   - **Productos → Importar desde Excel.** Subí la lista de artículos de Infoki y elegí qué columna es el nombre, el código y el rubro. Después destildá los productos que no se venden por mayor, o usá el filtro y *Desactivar los filtrados*.
   - **Clientes → Importar desde Excel**, igual que los productos.
   - **Usuarios:** creá uno por persona, con sus funciones. Ejemplo: Yamila con *Preparación* + *Despacho*, Benjamín con *Despacho*, cada vendedor con *Vendedor* y cada chofer con *Chofer*.

En tu computadora los datos se guardan en el archivo `pedidos.db`, dentro de la misma carpeta.

## Usarla desde el celular (por internet)

Para que la usen los vendedores y choferes, la app tiene que estar online y con una base de datos online. Una opción gratuita:

1. **Base de datos:** creá un proyecto gratis en Supabase y copiá la *connection string* (empieza con `postgresql://`).
2. **App:** subí la carpeta a un repositorio privado de GitHub y publicala en Streamlit Community Cloud.
3. En *Settings → Secrets* de la app pegá:
   `DATABASE_URL = "postgresql://..."` (tenés el modelo en `.streamlit/secrets.toml.ejemplo`).

Si la publicás igual que el sistema de gestión, usá ese mismo camino. Para entrar siempre hace falta usuario y contraseña, y cada persona ve solo su parte.

## Próximas mejoras pensadas

- Guardar la ubicación exacta del cliente (link de Google Maps) y armar la hoja de ruta del chofer.
- Foto o firma al entregar.
- Que el vendedor pueda modificar un pedido con faltantes (agregar un reemplazo) en lugar de solo aceptar o cancelar.
