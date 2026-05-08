# Panel de pagos VFC 2026

Panel HTML autocontenido para seguimiento diario de cobros de viajes de fin de curso.
Cruza datos de **Notion** (BBDD VIAJES, solo Confirmados ✅) con **Easymanager** (reservas).

## Archivos

```
panel-pagos-vfc/
├── index.html          ← El panel. Abrible directamente en navegador.
├── regenerar.py        ← Script Python para actualizar datos.
└── README.md           ← Este archivo.
```

## Uso rápido

### Ver el panel ahora mismo
Doble click en `index.html`. Abre en cualquier navegador. Sin internet, sin servidor.

### Actualizar datos (cuando llegan reservas nuevas)

1. Descarga los 3 CSVs:
   - **Easymanager Natuaventura**: exporta "todas las reservas" del año.
   - **Easymanager Respira Ocio**: ídem para la otra cuenta.
   - **Notion**: en la BBDD VIAJES, filtra `Categoría=Confirmado ✅` + `Sección=Viajes de fin de curso` y exporta a CSV.

2. Ejecuta:
   ```bash
   python3 regenerar.py \
       --easymanager-natu exportacion-natu.csv \
       --easymanager-respira exportacion-respira.csv \
       --notion VIAJES.csv
   ```

3. Se sobrescribe `index.html` con los datos del día.

### Requisitos

```bash
pip install pandas
```

---

## Despliegue en Cloudflare Pages

**Por qué Cloudflare Pages**: gratis, rápido, URL pública para que tus compañeros la abran desde cualquier sitio (móvil incluido) sin instalar nada.

### Opción A: Drag & drop (más simple, perfecto para empezar)

1. Entra en [https://pages.cloudflare.com](https://pages.cloudflare.com) y crea cuenta (gratis).
2. Click en **"Create a project"** → **"Direct Upload"**.
3. Nombre del proyecto: por ejemplo `panel-pagos-vfc`.
4. **Arrastra esta carpeta** completa (`panel-pagos-vfc/`) a la zona de subida.
5. Click en **"Deploy site"**.
6. En 30 segundos tendrás una URL tipo `https://panel-pagos-vfc.pages.dev`.

Esa URL la pasas a Álvaro/Jorge/Quique. La pueden guardar en marcadores o ponerla en pantalla del móvil.

### Opción B: Conectar con GitHub (despliegue automático)

Si quieres que cada `git push` redespliegue el panel:

1. Sube esta carpeta a un repo de GitHub (privado está bien).
2. En Cloudflare Pages → **"Connect to Git"** → selecciona el repo.
3. Build settings: **build command** vacío, **output directory** `/`.
4. Cada vez que hagas `git push` con un `index.html` actualizado, Cloudflare lo redespliega solo.

### Actualizar el panel desplegado

**Si usaste drag & drop**:
1. Genera el `index.html` nuevo con `python3 regenerar.py ...`.
2. En Cloudflare Pages → tu proyecto → **"Create new deployment"** → arrastra el `index.html` actualizado.

**Si conectaste con GitHub**:
1. Genera `index.html` nuevo.
2. `git commit -am "actualizar datos $(date +%Y-%m-%d)"` y `git push`.
3. Cloudflare lo despliega solo en ~1 minuto.

---

## Despliegue alternativo: Pi de CamperOS

Como tienes el Pi con FastAPI ya montado, puedes servir el panel desde ahí:

```python
# En tu app FastAPI
from fastapi.staticfiles import StaticFiles

app.mount("/panel-pagos", StaticFiles(directory="/ruta/a/panel-pagos-vfc", html=True), name="panel")
```

Y accedes desde `http://camperOS.local/panel-pagos/`. Si tienes el túnel Cloudflare configurado, también desde fuera de tu red.

---

## Cómo se interpreta el panel

### Barras horizontales (3 capas)

- 🟩 **Verde** = pagado
- 🟨 **Amarillo** = reservado pero no pagado
- ⬜ **Gris** = plazas estimadas libres (las que faltan por reservar)

### Niveles de urgencia

- 🟥 **Urgente** (<15 días con pendientes)
- 🟧 **Apretar** (15-21 días)
- 🟦 **Vigilar** (21-30 días)
- ⬜ **A tiempo** (>30 días)
- 🟩 **Cerrado** (todo cobrado)

### Punto de color = productor

- 🔵 Manu
- 🟣 Jorge
- 🟢 Álvaro (Dina)
- 🟠 Quique

### Filtros

- **Buscador**: por nombre del colegio.
- **Productor / Marca / Tipo**: filtros desplegables.
- **Ordenar**: por urgencia (default), fecha o € pendiente.
- **Vista Detalle / Compacto**: cambia el tamaño de fila.
- **Casillas**: ocultar pasados, cerrados o sin reservas.

---

## Datos en el panel

El JSON embebido en `index.html` contiene un campo por viaje:

| Campo | Descripción |
|-------|-------------|
| `c`   | Código contable (VFC26NNNN) |
| `n`   | Nombre del colegio |
| `m`   | Marca: `N` Natuaventura / `R` Respira Ocio |
| `b`   | Bloqueada (1/0) |
| `d`   | Venta directa (1) o plaza-a-plaza (0) |
| `e`   | Plazas estimadas |
| `r`   | Reservas hechas |
| `pa`  | Reservas pagadas |
| `t`   | Total facturado |
| `pg`  | Total cobrado |
| `pe`  | Pendiente de cobro |
| `f`   | Fecha inicio del viaje (YYYY-MM-DD) |
| `pr`  | Productor (Manu/Jorge/Álvaro/Quique) |

---

## Limitaciones conocidas

- El campo `bloqueada` no viene del CSV de Notion (no está exportable). Por defecto sale `0`. Si lo necesitas, se puede añadir como columna manual a la plantilla.
- Los nombres de viaje se truncan a 60 caracteres para que entren bien en compacto.
- La detección automática de "venta directa" se basa en heurística (1 reserva con importe alto). En el panel del chat de Claude, se cruza con el Excel del Índice para mayor precisión, pero aquí (regenerar.py) no se usa ese Excel para mantener el script simple.

## Datos sensibles

Este panel contiene importes y nombres de colegios. **No subir a un repo público de GitHub**. Si usas Cloudflare Pages con GitHub, hazlo en un repo **privado**.

---

Generado el 8 de mayo de 2026.
