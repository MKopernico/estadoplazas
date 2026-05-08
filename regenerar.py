#!/usr/bin/env python3
"""
regenerar.py - Regenera el panel de pagos VFC desde los 3 CSVs frescos.

Uso:
    python3 regenerar.py \\
        --easymanager-natu /ruta/exportacion-natu.csv \\
        --easymanager-respira /ruta/exportacion-respira.csv \\
        --notion /ruta/VIAJES.csv \\
        [--output index.html]

CSVs requeridos:
    - Easymanager Natuaventura: export "todas las reservas" del año.
    - Easymanager Respira Ocio: ídem para la otra cuenta.
    - Notion: export CSV de la BBDD VIAJES (filtrada idealmente por
      Categoría=Confirmado, Año=2025-2026, Sección=Viajes de fin de curso).

El script:
    1. Lee y filtra el CSV de Notion → solo Confirmados ✅.
    2. Cruza códigos (VFC-NNNN ↔ VFC26NNNN) con los CSVs de Easymanager.
    3. Suma reservas, pagadas, totales y pendientes por viaje.
    4. Inyecta el JSON resultante en la plantilla index.html.
    5. Actualiza la fecha de actualización.

Dependencias: pandas (pip install pandas).
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    print("ERROR: necesitas instalar pandas → pip install pandas", file=sys.stderr)
    sys.exit(1)


# === Configuración ===

MESES = {
    'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5, 'junio': 6,
    'julio': 7, 'agosto': 8, 'septiembre': 9, 'octubre': 10, 'noviembre': 11, 'diciembre': 12,
}

# Mapeo nombre productor en Notion → etiqueta en panel
PRODUCTOR_MAP = {
    'manu viajes': 'Manu',
    'manu': 'Manu',
    'jorge valladares': 'Jorge',
    'jorge': 'Jorge',
    'álvaro natuaventura': 'Álvaro',
    'alvaro natuaventura': 'Álvaro',
    'álvaro': 'Álvaro',
    'alvaro': 'Álvaro',
    'quike': 'Quique',
    'quique': 'Quique',
    'enrique': 'Quique',
}


# === Helpers ===

def parse_es_date(s):
    """Convierte '2 de junio de 2026 → 5 de junio de 2026' en (date_inicio, date_fin)."""
    if not isinstance(s, str):
        return None, None
    parts = re.split(r'[→\-–]+', s)

    def parse_one(t):
        m = re.match(r'\s*(\d{1,2})\s+de\s+(\w+)(?:\s+de\s+(\d{4}))?', t.strip(), re.I)
        if not m:
            return None
        d, mo_name, y = m.groups()
        mo = MESES.get(mo_name.lower())
        if not mo:
            return None
        if not y:
            return (int(d), mo, None)
        try:
            return datetime.date(int(y), mo, int(d))
        except ValueError:
            return None

    inicio = parse_one(parts[0]) if parts else None
    fin = parse_one(parts[1]) if len(parts) > 1 else None

    # Si inicio no tiene año, lo cogemos del fin
    if isinstance(inicio, tuple) and isinstance(fin, datetime.date):
        try:
            inicio = datetime.date(fin.year, inicio[1], inicio[0])
        except ValueError:
            inicio = None
    if isinstance(inicio, tuple):
        inicio = None
    if isinstance(fin, tuple):
        fin = None
    return inicio, fin


def normalize_code(notion_code):
    """VFC-1666 → VFC261666 (el formato que usa Easymanager)."""
    if not isinstance(notion_code, str):
        return None
    m = re.match(r'(VFC|SB)-(\d+)', notion_code.strip())
    if not m:
        return notion_code
    prefix, num = m.groups()
    return f"{prefix}26{num.zfill(4)}"


def map_productor(s):
    """Convierte nombres Notion en etiquetas cortas."""
    if not isinstance(s, str) or not s.strip():
        return None
    productores = []
    for nombre in re.split(r'\s*,\s*', s.strip()):
        n_lower = nombre.lower().strip()
        mapped = None
        for key, value in PRODUCTOR_MAP.items():
            if key in n_lower:
                mapped = value
                break
        productores.append(mapped if mapped else nombre.split()[0])
    return ' / '.join(productores) if productores else None


def parse_euro(s):
    """Convierte '1.234,56 €' (formato español) en float."""
    if pd.isna(s) or not s:
        return 0.0
    s_clean = re.sub(r'[^\d,.\-]', '', str(s))
    s_clean = s_clean.replace('.', '').replace(',', '.')
    try:
        return float(s_clean)
    except ValueError:
        return 0.0


# === Procesamiento ===

def procesar_notion(notion_csv):
    """Lee y filtra el CSV de Notion. Devuelve dict {code_norm: {...}}."""
    df = pd.read_csv(notion_csv, encoding='utf-8-sig')
    df = df[df['Categoría'] == 'Confirmado ✅'].copy()
    df['code_norm'] = df['Código Contable'].apply(normalize_code)
    df['fecha_inicio'], df['fecha_fin'] = zip(*df['Fechas de viaje'].apply(parse_es_date))
    df['productor'] = df['Producción'].apply(map_productor)

    result = {}
    for _, row in df.iterrows():
        code = row['code_norm']
        if not code or pd.isna(code):
            continue
        result[code] = {
            'fecha_inicio': row['fecha_inicio'].isoformat() if pd.notna(row['fecha_inicio']) and row['fecha_inicio'] else None,
            'fecha_fin': row['fecha_fin'].isoformat() if pd.notna(row['fecha_fin']) and row['fecha_fin'] else None,
            'productor': row['productor'] if pd.notna(row['productor']) else None,
            'viaje': row['Viaje'] if pd.notna(row['Viaje']) else code,
            'marca': row['Marca'] if pd.notna(row['Marca']) else 'Natuaventura',
            'pax': int(row['Nº Pax.']) if pd.notna(row['Nº Pax.']) else 0,
        }
    return result


def procesar_easymanager(csv1, csv2):
    """Lee ambos CSVs de Easymanager (Natu + Respira), suma por código."""
    df1 = pd.read_csv(csv1, sep=';', encoding='cp1252', dtype=str, low_memory=False)
    df2 = pd.read_csv(csv2, sep=';', encoding='cp1252', dtype=str, low_memory=False)
    df = pd.concat([df1, df2], ignore_index=True)
    df = df[df['Año'] == '2026'].copy()

    df['total_eur'] = df['Total'].apply(parse_euro)
    df['pagado_eur'] = df['Importe total pagado'].apply(parse_euro)
    df['pendiente_eur'] = (df['total_eur'] - df['pagado_eur']).clip(lower=0)

    agg = df.groupby('Código interno').agg(
        reservas_count=('Identificador único', 'count'),
        pagadas_count=('¿Pagado?', lambda s: (s == 'Sí').sum()),
        total_eur=('total_eur', 'sum'),
        pagado_eur=('pagado_eur', 'sum'),
        pendiente_eur=('pendiente_eur', 'sum'),
    ).reset_index()

    return {row['Código interno']: row for _, row in agg.iterrows()}


def construir_dataset(notion_data, em_data):
    """Cruza Notion + Easymanager → lista compacta para el panel."""
    trips = []
    for code, ndata in notion_data.items():
        em = em_data.get(code)
        if em is not None:
            reservas = int(em['reservas_count'])
            pagadas = int(em['pagadas_count'])
            total = round(float(em['total_eur']), 2)
            pagado = round(float(em['pagado_eur']), 2)
            pendiente = round(float(em['pendiente_eur']), 2)
        else:
            reservas = pagadas = 0
            total = pagado = pendiente = 0

        # Inferir si es venta directa (1 sola reserva con importe alto) o plaza-a-plaza
        is_directo = reservas == 1 and total > 1000

        trips.append({
            'c': code,
            'n': ndata['viaje'][:60],  # truncar nombre largo
            'm': 'N' if 'natuaventura' in ndata['marca'].lower() else 'R',
            'b': 0,  # bloqueada (no disponible en CSV Notion, default 0)
            'd': 1 if is_directo else 0,
            'e': 0 if is_directo else max(ndata['pax'], reservas),
            'r': reservas,
            'pa': pagadas,
            't': total,
            'pg': pagado,
            'pe': pendiente,
            'f': ndata['fecha_inicio'],
            'pr': ndata['productor'],
        })

    # Ordenar por fecha
    trips.sort(key=lambda t: (t['f'] or '9999-12-31', -t['pe']))
    return trips


def generar_html(trips, plantilla_path, output_path, fecha_actualizacion):
    """Inyecta trips y fecha en plantilla index.html."""
    html = Path(plantilla_path).read_text(encoding='utf-8')

    json_data = json.dumps(trips, ensure_ascii=False, separators=(',', ':'))
    total_pendiente = sum(t['pe'] for t in trips)
    meta = json.dumps({
        'fecha_actualizacion': fecha_actualizacion,
        'total_viajes': len(trips),
        'total_pendiente': round(total_pendiente),
    }, ensure_ascii=False)

    # Sustituir el contenido de los <script id="META"> y <script id="D">
    html = re.sub(
        r'<script id="META" type="application/json">[^<]*</script>',
        f'<script id="META" type="application/json">{meta}</script>',
        html
    )
    html = re.sub(
        r'<script id="D" type="application/json">[^<]*</script>',
        f'<script id="D" type="application/json">{json_data}</script>',
        html
    )

    Path(output_path).write_text(html, encoding='utf-8')


# === Main ===

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--easymanager-natu', required=True, help='CSV Easymanager Natuaventura')
    parser.add_argument('--easymanager-respira', required=True, help='CSV Easymanager Respira Ocio')
    parser.add_argument('--notion', required=True, help='CSV export de Notion BBDD VIAJES')
    parser.add_argument('--output', default='index.html', help='Ruta de salida del HTML (default: index.html)')
    parser.add_argument('--plantilla', default=None, help='Plantilla HTML (default: index.html del mismo directorio)')
    args = parser.parse_args()

    # Si no se da plantilla, asume que es el index.html del directorio del script
    plantilla = args.plantilla or str(Path(__file__).parent / 'index.html')
    if not Path(plantilla).exists():
        print(f"ERROR: no encuentro la plantilla {plantilla}", file=sys.stderr)
        sys.exit(1)

    print(f"📥 Leyendo Notion: {args.notion}")
    notion_data = procesar_notion(args.notion)
    print(f"   ✓ {len(notion_data)} viajes Confirmados ✅")

    print(f"📥 Leyendo Easymanager (Natu + Respira)...")
    em_data = procesar_easymanager(args.easymanager_natu, args.easymanager_respira)
    print(f"   ✓ {len(em_data)} viajes con reservas")

    print(f"🔀 Cruzando datos...")
    trips = construir_dataset(notion_data, em_data)
    total_pendiente = sum(t['pe'] for t in trips)
    print(f"   ✓ {len(trips)} viajes en panel · {total_pendiente:,.0f} € pendientes")

    # Por productor
    prod_stats = {}
    for t in trips:
        p = t['pr'] or '(sin productor)'
        prod_stats[p] = prod_stats.get(p, 0) + t['pe']
    print("   Por productor:")
    for p, pe in sorted(prod_stats.items(), key=lambda x: -x[1]):
        print(f"     {p:20} {pe:>10,.0f} €")

    print(f"💾 Generando {args.output}")
    fecha_hoy = datetime.date.today().isoformat()
    generar_html(trips, plantilla, args.output, fecha_hoy)
    print(f"✅ Listo. Sube este archivo a Cloudflare Pages para actualizar el panel.")


if __name__ == '__main__':
    main()
