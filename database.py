"""Acceso a datos con PostgreSQL permanente y respaldo SQLite local."""

import os
import sqlite3
import hashlib
import unicodedata
from pathlib import Path

from sqlalchemy import create_engine, text


DB_NAME = "granulacion_planta.db"
DB_PATH = Path(__file__).resolve().parent / DB_NAME
RESET_MARKER = Path(__file__).resolve().parent / ".datos_reiniciados"

COMPOSICION_NUCLEOS = {
    "Núcleo 3": [
        ("carbonato_calcio_kg", "Carbonato de calcio (kg)"),
        ("melaza_kg", "Melaza (kg)"),
        ("lignosulfonato_kg", "Lignosulfonato (kg)"),
        ("oxido_magnesio_kg", "Óxido de magnesio (kg)"),
        ("yeso_kg", "Yeso (kg)"),
        ("agua_l", "Agua (L)"),
    ],
    "Núcleo 5": [
        ("dolomita_kg", "Dolomita (kg)"),
        ("melaza_kg", "Melaza (kg)"),
        ("lignosulfonato_kg", "Lignosulfonato (kg)"),
        ("oxido_magnesio_kg", "Óxido de magnesio (kg)"),
        ("yeso_kg", "Yeso (kg)"),
        ("agua_l", "Agua (L)"),
    ],
}

MATERIAS_PRIMAS = [
    ("Carbonato de calcio", "carbonato_calcio_kg", "kg"),
    ("Dolomita", "dolomita_kg", "kg"),
    ("Melaza", "melaza_kg", "kg"),
    ("Lignosulfonato", "lignosulfonato_kg", "kg"),
    ("Óxido de magnesio", "oxido_magnesio_kg", "kg"),
    ("Yeso", "yeso_kg", "kg"),
    ("Agua", "agua_l", "L"),
]

_pg_engine = None


def obtener_database_url():
    """Obtiene DATABASE_URL de variables de entorno o de st.secrets."""
    url = os.getenv("DATABASE_URL")
    if url:
        return url

    try:
        import streamlit as st
        url = st.secrets.get("DATABASE_URL")
        if url:
            return str(url)
    except Exception:
        pass
    return None


def usar_postgresql(db_path=None):
    return db_path is None and obtener_database_url() is not None


def get_pg_engine():
    global _pg_engine
    if _pg_engine is None:
        url = obtener_database_url()
        if not url:
            raise RuntimeError("DATABASE_URL no esta configurada.")
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        _pg_engine = create_engine(url, pool_pre_ping=True)
    return _pg_engine


def get_connection(db_path=None):
    """Abre PostgreSQL mediante SQLAlchemy o SQLite como respaldo."""
    if usar_postgresql(db_path):
        return get_pg_engine().connect()

    path = DB_PATH if db_path is None else Path(db_path)
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def crear_tablas(db_path=None):
    """Crea las tablas operativas en el backend seleccionado."""
    if usar_postgresql(db_path):
        with get_connection(db_path) as connection:
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS recepciones_almacen (
                    id BIGSERIAL PRIMARY KEY, num_formato TEXT NOT NULL,
                    mes TEXT NOT NULL, fecha TEXT NOT NULL, turno TEXT NOT NULL,
                    tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                    materia_prima TEXT NOT NULL,
                    unidad TEXT NOT NULL CHECK (unidad IN ('kg', 'L', 'bultos')),
                    cantidad_solicitada DOUBLE PRECISION NOT NULL,
                    cantidad_recibida DOUBLE PRECISION NOT NULL,
                    lote_remision TEXT, entrega_almacen TEXT, recibe_granulacion TEXT,
                    observaciones TEXT
                )
            """))
            connection.execute(text(
                "ALTER TABLE recepciones_almacen "
                "ADD COLUMN IF NOT EXISTS fecha_solicitud TEXT"
            ))
            connection.execute(text(
                "ALTER TABLE recepciones_almacen "
                "ADD COLUMN IF NOT EXISTS fecha_entrega TEXT"
            ))
            for columna in (
                "estado TEXT DEFAULT 'Solicitado'",
                "solicitado_por TEXT",
            ):
                connection.execute(text(
                    f"ALTER TABLE recepciones_almacen ADD COLUMN IF NOT EXISTS {columna}"
                ))
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS consumo_materias_primas (
                    id BIGSERIAL PRIMARY KEY, mes TEXT NOT NULL, fecha TEXT NOT NULL,
                    tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                    carbonato_calcio_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
                    dolomita_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
                    melaza_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
                    lignosulfonato_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
                    oxido_magnesio_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
                    yeso_kg DOUBLE PRECISION NOT NULL DEFAULT 0,
                    agua_l DOUBLE PRECISION NOT NULL DEFAULT 0, observaciones TEXT
                )
            """))
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS produccion_turno (
                    id BIGSERIAL PRIMARY KEY, num_formato TEXT NOT NULL,
                    fecha TEXT NOT NULL, turno TEXT NOT NULL,
                    tipo_nucleo TEXT NOT NULL, operador TEXT NOT NULL,
                    hora_inicio TEXT NOT NULL, hora_fin TEXT NOT NULL,
                    temp_quemador_c DOUBLE PRECISION NOT NULL,
                    producto_estandar_kg DOUBLE PRECISION NOT NULL,
                    fino_kg DOUBLE PRECISION NOT NULL, grueso_kg DOUBLE PRECISION NOT NULL,
                    total_salida_kg DOUBLE PRECISION NOT NULL,
                    observaciones TEXT, firma_operador TEXT, firma_supervisor TEXT
                )
            """))
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS produccion_molienda (
                    id BIGSERIAL PRIMARY KEY, fecha TEXT NOT NULL,
                    turno TEXT NOT NULL, numero_lote TEXT NOT NULL,
                    operador TEXT NOT NULL, materia_prima TEXT NOT NULL,
                    entrada_kg DOUBLE PRECISION NOT NULL, molido_kg DOUBLE PRECISION NOT NULL,
                    merma_kg DOUBLE PRECISION NOT NULL, rendimiento_pct DOUBLE PRECISION NOT NULL,
                    hora_inicio TEXT NOT NULL, hora_fin TEXT NOT NULL, observaciones TEXT,
                    big_bags INTEGER DEFAULT 0, mineral_bruto TEXT,
                    densidad_aparente DOUBLE PRECISION, malla_control TEXT
                )
            """))
            connection.execute(text(
                "ALTER TABLE produccion_molienda "
                "ADD COLUMN IF NOT EXISTS big_bags INTEGER DEFAULT 0"
            ))
            for columna in (
                "mineral_bruto TEXT",
                "densidad_aparente DOUBLE PRECISION",
                "malla_control TEXT",
            ):
                connection.execute(text(
                    f"ALTER TABLE produccion_molienda "
                    f"ADD COLUMN IF NOT EXISTS {columna}"
                ))
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS operadores (
                    id BIGSERIAL PRIMARY KEY, codigo TEXT UNIQUE NOT NULL,
                    nombre_completo TEXT NOT NULL, area TEXT NOT NULL, activo BOOLEAN NOT NULL DEFAULT TRUE
                )
            """))
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS usuarios (
                    id BIGSERIAL PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, rol TEXT NOT NULL
                )
            """))
            connection.commit()
        return

    with get_connection(db_path) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS recepciones_almacen (
                id INTEGER PRIMARY KEY AUTOINCREMENT, num_formato TEXT NOT NULL,
                mes TEXT NOT NULL, fecha TEXT NOT NULL, turno TEXT NOT NULL,
                tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                materia_prima TEXT NOT NULL,
                unidad TEXT NOT NULL CHECK (unidad IN ('kg', 'L', 'bultos')),
                cantidad_solicitada REAL NOT NULL, cantidad_recibida REAL NOT NULL,
                lote_remision TEXT, entrega_almacen TEXT, recibe_granulacion TEXT,
                observaciones TEXT
            );
            CREATE TABLE IF NOT EXISTS consumo_materias_primas (
                id INTEGER PRIMARY KEY AUTOINCREMENT, mes TEXT NOT NULL,
                fecha TEXT NOT NULL, tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                carbonato_calcio_kg REAL NOT NULL DEFAULT 0, dolomita_kg REAL NOT NULL DEFAULT 0,
                melaza_kg REAL NOT NULL DEFAULT 0, lignosulfonato_kg REAL NOT NULL DEFAULT 0,
                oxido_magnesio_kg REAL NOT NULL DEFAULT 0, yeso_kg REAL NOT NULL DEFAULT 0,
                agua_l REAL NOT NULL DEFAULT 0, observaciones TEXT
            );
            CREATE TABLE IF NOT EXISTS produccion_turno (
                id INTEGER PRIMARY KEY AUTOINCREMENT, num_formato TEXT NOT NULL,
                fecha TEXT NOT NULL, turno TEXT NOT NULL,
                tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                operador TEXT NOT NULL, hora_inicio TEXT NOT NULL, hora_fin TEXT NOT NULL,
                temp_quemador_c REAL NOT NULL, producto_estandar_kg REAL NOT NULL,
                fino_kg REAL NOT NULL, grueso_kg REAL NOT NULL, total_salida_kg REAL NOT NULL,
                observaciones TEXT, firma_operador TEXT, firma_supervisor TEXT
            );
            CREATE TABLE IF NOT EXISTS produccion_molienda (
                id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT NOT NULL,
                turno TEXT NOT NULL, numero_lote TEXT NOT NULL,
                operador TEXT NOT NULL, materia_prima TEXT NOT NULL,
                entrada_kg REAL NOT NULL, molido_kg REAL NOT NULL,
                merma_kg REAL NOT NULL, rendimiento_pct REAL NOT NULL,
                hora_inicio TEXT NOT NULL, hora_fin TEXT NOT NULL, observaciones TEXT,
                big_bags INTEGER NOT NULL DEFAULT 0,
                mineral_bruto TEXT, densidad_aparente REAL, malla_control TEXT
            );
            CREATE TABLE IF NOT EXISTS operadores (
                id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT UNIQUE NOT NULL,
                nombre_completo TEXT NOT NULL, area TEXT NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL, rol TEXT NOT NULL
            );
        """)
        columnas = {
            fila[1] for fila in connection.execute(
                "PRAGMA table_info(recepciones_almacen)"
            ).fetchall()
        }
        if "fecha_solicitud" not in columnas:
            connection.execute(
                "ALTER TABLE recepciones_almacen ADD COLUMN fecha_solicitud TEXT"
            )
        if "fecha_entrega" not in columnas:
            connection.execute(
                "ALTER TABLE recepciones_almacen ADD COLUMN fecha_entrega TEXT"
            )
        if "estado" not in columnas:
            connection.execute(
                "ALTER TABLE recepciones_almacen ADD COLUMN estado TEXT DEFAULT 'Solicitado'"
            )
        if "solicitado_por" not in columnas:
            connection.execute(
                "ALTER TABLE recepciones_almacen ADD COLUMN solicitado_por TEXT"
            )
        molienda_columnas = {
            fila[1] for fila in connection.execute(
                "PRAGMA table_info(produccion_molienda)"
            ).fetchall()
        }
        if "big_bags" not in molienda_columnas:
            connection.execute(
                "ALTER TABLE produccion_molienda "
                "ADD COLUMN big_bags INTEGER NOT NULL DEFAULT 0"
            )
        for columna, definicion in (
            ("mineral_bruto", "TEXT"),
            ("densidad_aparente", "REAL"),
            ("malla_control", "TEXT"),
        ):
            if columna not in molienda_columnas:
                connection.execute(
                    f"ALTER TABLE produccion_molienda "
                    f"ADD COLUMN {columna} {definicion}"
                )


def sembrar_datos_demo(db_path=None):
    """Inserta dos registros por tabla solo cuando la tabla esta vacia."""
    if db_path is None and RESET_MARKER.exists():
        crear_tablas(db_path)
        return
    crear_tablas(db_path)

    if usar_postgresql(db_path):
        with get_connection(db_path) as connection:
            tablas = (
                ("recepciones_almacen", "SELECT COUNT(*) AS total FROM recepciones_almacen"),
                ("consumo_materias_primas", "SELECT COUNT(*) AS total FROM consumo_materias_primas"),
                ("produccion_turno", "SELECT COUNT(*) AS total FROM produccion_turno"),
            )
            if connection.execute(text(tablas[0][1])).scalar_one() == 0:
                connection.execute(text("""INSERT INTO recepciones_almacen
                    (num_formato, mes, fecha, turno, tipo_nucleo, materia_prima, unidad,
                     cantidad_solicitada, cantidad_recibida, lote_remision, entrega_almacen,
                     recibe_granulacion, observaciones)
                    VALUES (:num_formato, :mes, :fecha, :turno, :tipo_nucleo, :materia_prima,
                            :unidad, :cantidad_solicitada, :cantidad_recibida, :lote_remision,
                            :entrega_almacen, :recibe_granulacion, :observaciones)"""),
                    [
                        {"num_formato":"RA-001","mes":"2026-12","fecha":"2026-12-20","turno":"Mañana","tipo_nucleo":"Núcleo 3","materia_prima":"Carbonato de calcio","unidad":"kg","cantidad_solicitada":1000,"cantidad_recibida":980,"lote_remision":"L-1001","entrega_almacen":"Operador Almacén","recibe_granulacion":"Operador Granulación","observaciones":"Pesaje muestra diferencia."},
                        {"num_formato":"RA-002","mes":"2026-12","fecha":"2026-12-21","turno":"Tarde","tipo_nucleo":"Núcleo 5","materia_prima":"Dolomita","unidad":"kg","cantidad_solicitada":800,"cantidad_recibida":800,"lote_remision":"L-1002","entrega_almacen":"Operador Almacén","recibe_granulacion":"Operador Granulación","observaciones":"Recepción completa."},
                    ])
            if connection.execute(text(tablas[1][1])).scalar_one() == 0:
                connection.execute(text("""INSERT INTO consumo_materias_primas
                    (mes, fecha, tipo_nucleo, carbonato_calcio_kg, dolomita_kg, melaza_kg,
                     lignosulfonato_kg, oxido_magnesio_kg, yeso_kg, agua_l, observaciones)
                    VALUES (:mes, :fecha, :tipo_nucleo, :carbonato_calcio_kg, :dolomita_kg,
                            :melaza_kg, :lignosulfonato_kg, :oxido_magnesio_kg, :yeso_kg,
                            :agua_l, :observaciones)"""),
                    [
                        {"mes":"2026-12","fecha":"2026-12-20","tipo_nucleo":"Núcleo 3","carbonato_calcio_kg":620,"dolomita_kg":0,"melaza_kg":95,"lignosulfonato_kg":18,"oxido_magnesio_kg":24,"yeso_kg":32,"agua_l":150,"observaciones":"Lote demostrativo."},
                        {"mes":"2026-12","fecha":"2026-12-21","tipo_nucleo":"Núcleo 5","carbonato_calcio_kg":0,"dolomita_kg":680,"melaza_kg":90,"lignosulfonato_kg":16,"oxido_magnesio_kg":22,"yeso_kg":28,"agua_l":140,"observaciones":"Lote demostrativo."},
                    ])
            if connection.execute(text(tablas[2][1])).scalar_one() == 0:
                connection.execute(text("""INSERT INTO produccion_turno
                    (num_formato, fecha, turno, tipo_nucleo, operador, hora_inicio, hora_fin,
                     temp_quemador_c, producto_estandar_kg, fino_kg, grueso_kg,
                     total_salida_kg, observaciones, firma_operador, firma_supervisor)
                    VALUES (:num_formato, :fecha, :turno, :tipo_nucleo, :operador,
                            :hora_inicio, :hora_fin, :temp_quemador_c,
                            :producto_estandar_kg, :fino_kg, :grueso_kg,
                            :total_salida_kg, :observaciones, :firma_operador, :firma_supervisor)"""),
                    [
                        {"num_formato":"PG-001","fecha":"2026-12-20","turno":"Mañana","tipo_nucleo":"Núcleo 3","operador":"Operador Demo","hora_inicio":"06:00","hora_fin":"14:00","temp_quemador_c":680,"producto_estandar_kg":750,"fino_kg":85,"grueso_kg":65,"total_salida_kg":900,"observaciones":"Turno demostrativo.","firma_operador":"OP-100","firma_supervisor":"SUP-100"},
                        {"num_formato":"PG-002","fecha":"2026-12-21","turno":"Noche","tipo_nucleo":"Núcleo 5","operador":"Operador Demo","hora_inicio":"22:00","hora_fin":"06:00","temp_quemador_c":690,"producto_estandar_kg":810,"fino_kg":70,"grueso_kg":60,"total_salida_kg":940,"observaciones":"Turno demostrativo.","firma_operador":"OP-101","firma_supervisor":"SUP-101"},
                    ])
            connection.commit()
        return

    with get_connection(db_path) as connection:
        if connection.execute("SELECT COUNT(*) FROM recepciones_almacen").fetchone()[0] == 0:
            connection.executemany(
                """INSERT INTO recepciones_almacen
                (num_formato, mes, fecha, turno, tipo_nucleo, materia_prima, unidad,
                 cantidad_solicitada, cantidad_recibida, lote_remision, entrega_almacen,
                 recibe_granulacion, observaciones)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    ("RA-001", "2026-12", "2026-12-20", "Mañana", "Núcleo 3",
                     "Carbonato de calcio", "kg", 1000, 980, "L-1001",
                     "Operador Almacén", "Operador Granulación", "Pesaje muestra diferencia."),
                    ("RA-002", "2026-12", "2026-12-21", "Tarde", "Núcleo 5",
                     "Dolomita", "kg", 800, 800, "L-1002",
                     "Operador Almacén", "Operador Granulación", "Recepción completa."),
                ],
            )

        if connection.execute("SELECT COUNT(*) FROM consumo_materias_primas").fetchone()[0] == 0:
            connection.executemany(
                """INSERT INTO consumo_materias_primas
                (mes, fecha, tipo_nucleo, carbonato_calcio_kg, dolomita_kg,
                 melaza_kg, lignosulfonato_kg, oxido_magnesio_kg, yeso_kg,
                 agua_l, observaciones)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    ("2026-12", "2026-12-20", "Núcleo 3", 620, 0, 95, 18, 24, 32, 150, "Lote demostrativo."),
                    ("2026-12", "2026-12-21", "Núcleo 5", 0, 680, 90, 16, 22, 28, 140, "Lote demostrativo."),
                ],
            )

        if connection.execute("SELECT COUNT(*) FROM produccion_turno").fetchone()[0] == 0:
            connection.executemany(
                """INSERT INTO produccion_turno
                (num_formato, fecha, turno, tipo_nucleo, operador, hora_inicio,
                 hora_fin, temp_quemador_c, producto_estandar_kg, fino_kg, grueso_kg,
                 total_salida_kg, observaciones, firma_operador, firma_supervisor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    ("PG-001", "2026-12-20", "Mañana", "Núcleo 3", "Operador Demo",
                     "06:00", "14:00", 680, 750, 85, 65, 900, "Turno demostrativo.",
                     "OP-100", "SUP-100"),
                    ("PG-002", "2026-12-21", "Noche", "Núcleo 5", "Operador Demo",
                     "22:00", "06:00", 690, 810, 70, 60, 940, "Turno demostrativo.",
                     "OP-101", "SUP-101"),
                ],
            )


def calcular_total_salida(producto_estandar, fino, grueso):
    """Calcula el total producido en kg."""
    return float(producto_estandar) + float(fino) + float(grueso)


def calcular_diferencia_recepcion(cantidad_solicitada, cantidad_recibida):
    """Devuelve recibida menos solicitada; negativa indica faltante."""
    return float(cantidad_recibida) - float(cantidad_solicitada)


def calcular_porcentajes_produccion(producto_estandar, fino, grueso):
    """Calcula los porcentajes Estándar, Fino y Grueso sobre la salida total."""
    estandar = float(producto_estandar)
    fino = float(fino)
    grueso = float(grueso)
    total = estandar + fino + grueso
    if total == 0:
        return {"% Estándar": 0.0, "% Fino": 0.0, "% Grueso": 0.0}
    return {
        "% Estándar": estandar / total * 100,
        "% Fino": fino / total * 100,
        "% Grueso": grueso / total * 100,
    }


def calcular_merma_molienda(entrada_kg, molido_kg):
    kg_bruto = float(entrada_kg)
    kg_fino = float(molido_kg)
    merma = kg_bruto - kg_fino
    porcentaje_merma = (merma / kg_bruto * 100) if kg_bruto else 0.0
    return merma, porcentaje_merma


def calcular_peso_promedio_big_bag(kg_fino, big_bags):
    """Devuelve el peso promedio por Big Bag; cero si no hay empacado."""
    cantidad = int(big_bags)
    return float(kg_fino) / cantidad if cantidad > 0 else 0.0


def calcular_saldo_almacen(recepciones, consumos):
    """Saldo por materia prima = recibidos en recepciones - consumos registrados."""
    saldos = {nombre: 0.0 for nombre, _, _ in MATERIAS_PRIMAS}

    def normalizar(nombre):
        texto = unicodedata.normalize("NFKD", str(nombre or "")).strip().lower()
        return "".join(caracter for caracter in texto if not unicodedata.combining(caracter))

    canonicos = {normalizar(nombre): nombre for nombre, _, _ in MATERIAS_PRIMAS}

    for recepcion in recepciones:
        nombre_real = canonicos.get(normalizar(recepcion.get("materia_prima")))
        if nombre_real:
            saldos[nombre_real] += float(recepcion.get("cantidad_recibida") or 0)
    for consumo in consumos:
        for nombre, campo, _ in MATERIAS_PRIMAS:
            saldos[nombre] -= float(consumo.get(campo) or 0)
    return saldos


def calcular_dias_entrega(fecha_solicitud, fecha_entrega):
    """Calcula días transcurridos entre solicitud y entrega."""
    inicio = fecha_solicitud
    fin = fecha_entrega
    if isinstance(inicio, str):
        from datetime import date
        inicio = date.fromisoformat(inicio)
    if isinstance(fin, str):
        from datetime import date
        fin = date.fromisoformat(fin)
    return (fin - inicio).days


def calcular_total_mezclado_nucleo_3(carbonato, melaza, lignosulfonato, oxido, yeso, agua):
    """Calcula el total mezclado registrado para el Núcleo 3."""
    return sum(float(valor) for valor in
               (carbonato, melaza, lignosulfonato, oxido, yeso, agua))


def calcular_total_mezclado_nucleo_5(dolomita, melaza, lignosulfonato, oxido, yeso, agua):
    """Calcula el total mezclado registrado para el Núcleo 5."""
    return sum(float(valor) for valor in
               (dolomita, melaza, lignosulfonato, oxido, yeso, agua))


def guardar_recepcion(datos, db_path=None):
    datos = dict(datos)
    datos.setdefault("fecha_solicitud", datos.get("fecha"))
    datos.setdefault("fecha_entrega", datos.get("fecha"))
    datos.setdefault("estado", "Solicitado")
    datos.setdefault("solicitado_por", "")
    with get_connection(db_path) as connection:
        sql = """INSERT INTO recepciones_almacen
            (num_formato, mes, fecha, turno, tipo_nucleo, materia_prima, unidad,
             cantidad_solicitada, cantidad_recibida, lote_remision, entrega_almacen,
             recibe_granulacion, observaciones, fecha_solicitud, fecha_entrega,
             estado, solicitado_por)
            VALUES (:num_formato, :mes, :fecha, :turno, :tipo_nucleo, :materia_prima,
                    :unidad, :cantidad_solicitada, :cantidad_recibida, :lote_remision,
                    :entrega_almacen, :recibe_granulacion, :observaciones,
                    :fecha_solicitud, :fecha_entrega, :estado, :solicitado_por)"""
        connection.execute(text(sql), datos) if usar_postgresql(db_path) else connection.execute(sql, datos)
        if usar_postgresql(db_path):
            connection.commit()


def guardar_solicitud_multiples(num_lote, tipo_nucleo, fecha_solicitud,
                               solicitado_por, solicitudes, db_path=None):
    """Guarda una solicitud por materia prima con estado Solicitado."""
    for nombre, cantidad_solicitada in solicitudes.items():
        cantidad = float(cantidad_solicitada)
        if cantidad <= 0:
            continue
        unidad = next((u for n, _, u in MATERIAS_PRIMAS if n == nombre), "kg")
        guardar_recepcion({
            "num_formato": num_lote,
            "mes": str(fecha_solicitud)[:7],
            "fecha": str(fecha_solicitud),
            "turno": "Mañana",
            "tipo_nucleo": tipo_nucleo if tipo_nucleo in ("Núcleo 3", "Núcleo 5") else "Núcleo 3",
            "materia_prima": nombre,
            "unidad": unidad,
            "cantidad_solicitada": cantidad,
            "cantidad_recibida": 0,
            "lote_remision": num_lote,
            "entrega_almacen": "",
            "recibe_granulacion": "",
            "observaciones": "Solicitud pendiente",
            "fecha_solicitud": str(fecha_solicitud),
            "fecha_entrega": "",
            "estado": "Solicitado",
            "solicitado_por": solicitado_por,
        }, db_path)


def recibir_solicitud(num_lote, cantidades_recibidas, fecha_entrega,
                      entrega_almacen, recibe_granulacion, db_path=None):
    """Actualiza las filas pendientes de un lote con cantidades reales recibidas."""
    def normalizar(nombre):
        texto = unicodedata.normalize("NFKD", str(nombre or "")).strip().lower()
        return "".join(caracter for caracter in texto if not unicodedata.combining(caracter))

    with get_connection(db_path) as connection:
        cantidades_normalizadas = {
            normalizar(nombre): float(cantidad)
            for nombre, cantidad in cantidades_recibidas.items()
        }
        if usar_postgresql(db_path):
            filas = connection.execute(
                text("""SELECT id, materia_prima FROM recepciones_almacen
                        WHERE num_formato=:lote AND estado='Solicitado'"""),
                {"lote": num_lote},
            ).mappings().all()
        else:
            filas = connection.execute(
                """SELECT id, materia_prima FROM recepciones_almacen
                   WHERE num_formato=? AND estado='Solicitado'""",
                (num_lote,),
            ).fetchall()

        for fila in filas:
            id_fila = fila["id"]
            nombre_normalizado = normalizar(
                fila["materia_prima"] if hasattr(fila, "keys") else fila[1]
            )
            if nombre_normalizado not in cantidades_normalizadas:
                continue
            cantidad_real = cantidades_normalizadas[nombre_normalizado]
            if usar_postgresql(db_path):
                connection.execute(text("""UPDATE recepciones_almacen
                    SET cantidad_recibida=:cantidad, fecha_entrega=:fecha_entrega,
                        entrega_almacen=:entrega, recibe_granulacion=:recibe,
                        estado='Recibido', observaciones='Recepción registrada'
                    WHERE id=:id_fila"""),
                    {"cantidad":cantidad_real,"fecha_entrega":str(fecha_entrega),
                     "entrega":entrega_almacen,"recibe":recibe_granulacion,
                     "id_fila":id_fila})
            else:
                connection.execute("""UPDATE recepciones_almacen
                    SET cantidad_recibida=?, fecha_entrega=?,
                        entrega_almacen=?, recibe_granulacion=?,
                        estado='Recibido', observaciones='Recepción registrada'
                    WHERE id=?""",
                    (cantidad_real,str(fecha_entrega),entrega_almacen,
                     recibe_granulacion,id_fila))
        if usar_postgresql(db_path):
            connection.commit()


def guardar_consumo(datos, db_path=None):
    with get_connection(db_path) as connection:
        sql = """INSERT INTO consumo_materias_primas
            (mes, fecha, tipo_nucleo, carbonato_calcio_kg, dolomita_kg,
             melaza_kg, lignosulfonato_kg, oxido_magnesio_kg, yeso_kg,
             agua_l, observaciones)
            VALUES (:mes, :fecha, :tipo_nucleo, :carbonato_calcio_kg,
                    :dolomita_kg, :melaza_kg, :lignosulfonato_kg,
                    :oxido_magnesio_kg, :yeso_kg, :agua_l, :observaciones)"""
        connection.execute(text(sql), datos) if usar_postgresql(db_path) else connection.execute(sql, datos)
        if usar_postgresql(db_path):
            connection.commit()


def sincronizar_historial_consumos(filas_originales, filas_editadas, db_path=None):
    """Persiste altas, cambios y eliminaciones del historial de consumos."""
    ids_originales = {
        int(fila["id"]) for fila in filas_originales
        if fila.get("id") is not None
    }
    ids_presentes = set()

    campos_numericos = (
        "carbonato_calcio_kg",
        "dolomita_kg",
        "melaza_kg",
        "lignosulfonato_kg",
        "oxido_magnesio_kg",
        "yeso_kg",
        "agua_l",
    )

    with get_connection(db_path) as connection:
        for fila in filas_editadas:
            datos = dict(fila)
            fecha = str(datos.get("fecha") or "")
            if len(fecha) < 7:
                continue
            tipo_nucleo = datos.get("tipo_nucleo")
            if tipo_nucleo not in ("Núcleo 3", "Núcleo 5"):
                continue

            datos["mes"] = fecha[:7]
            datos["observaciones"] = datos.get("observaciones") or ""
            for campo in campos_numericos:
                try:
                    datos[campo] = float(datos.get(campo) or 0)
                except (TypeError, ValueError):
                    datos[campo] = 0.0

            id_valor = datos.get("id")
            try:
                id_valor = int(id_valor) if id_valor not in (None, "") else None
            except (TypeError, ValueError):
                id_valor = None

            if id_valor is not None:
                ids_presentes.add(id_valor)
                asignaciones = ", ".join(
                    f"{campo} = :{campo}" for campo in (
                        "mes", "fecha", "tipo_nucleo", *campos_numericos, "observaciones"
                    )
                )
                parametros = {
                    campo: datos.get(campo)
                    for campo in ("mes", "fecha", "tipo_nucleo", *campos_numericos, "observaciones")
                }
                parametros["id"] = id_valor
                if usar_postgresql(db_path):
                    connection.execute(
                        text(f"UPDATE consumo_materias_primas SET {asignaciones} WHERE id = :id"),
                        parametros,
                    )
                else:
                    asignaciones_sql = ", ".join(
                        f"{campo} = ?" for campo in (
                            "mes", "fecha", "tipo_nucleo", *campos_numericos, "observaciones"
                        )
                    )
                    connection.execute(
                        f"UPDATE consumo_materias_primas SET {asignaciones_sql} WHERE id = ?",
                        [
                            parametros[campo]
                            for campo in ("mes", "fecha", "tipo_nucleo", *campos_numericos, "observaciones")
                        ] + [id_valor],
                    )
            else:
                if usar_postgresql(db_path):
                    connection.execute(text("""
                        INSERT INTO consumo_materias_primas
                        (mes, fecha, tipo_nucleo, carbonato_calcio_kg, dolomita_kg,
                         melaza_kg, lignosulfonato_kg, oxido_magnesio_kg, yeso_kg,
                         agua_l, observaciones)
                        VALUES (:mes, :fecha, :tipo_nucleo, :carbonato_calcio_kg,
                                :dolomita_kg, :melaza_kg, :lignosulfonato_kg,
                                :oxido_magnesio_kg, :yeso_kg, :agua_l, :observaciones)
                    """), datos)
                else:
                    connection.execute("""
                        INSERT INTO consumo_materias_primas
                        (mes, fecha, tipo_nucleo, carbonato_calcio_kg, dolomita_kg,
                         melaza_kg, lignosulfonato_kg, oxido_magnesio_kg, yeso_kg,
                         agua_l, observaciones)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, [
                        datos["mes"], datos["fecha"], datos["tipo_nucleo"],
                        datos["carbonato_calcio_kg"], datos["dolomita_kg"],
                        datos["melaza_kg"], datos["lignosulfonato_kg"],
                        datos["oxido_magnesio_kg"], datos["yeso_kg"],
                        datos["agua_l"], datos["observaciones"],
                    ])

        ids_eliminados = ids_originales - ids_presentes
        for id_eliminado in ids_eliminados:
            if usar_postgresql(db_path):
                connection.execute(
                    text("DELETE FROM consumo_materias_primas WHERE id = :id"),
                    {"id": id_eliminado},
                )
            else:
                connection.execute(
                    "DELETE FROM consumo_materias_primas WHERE id = ?",
                    (id_eliminado,),
                )
        if usar_postgresql(db_path):
            connection.commit()

    return len(ids_presentes), len(ids_eliminados)


def guardar_produccion(datos, db_path=None):
    with get_connection(db_path) as connection:
        sql = """INSERT INTO produccion_turno
            (num_formato, fecha, turno, tipo_nucleo, operador, hora_inicio,
             hora_fin, temp_quemador_c, producto_estandar_kg, fino_kg, grueso_kg,
             total_salida_kg, observaciones, firma_operador, firma_supervisor)
            VALUES (:num_formato, :fecha, :turno, :tipo_nucleo, :operador,
                    :hora_inicio, :hora_fin, :temp_quemador_c,
                    :producto_estandar_kg, :fino_kg, :grueso_kg,
                    :total_salida_kg, :observaciones, :firma_operador,
                    :firma_supervisor)"""
        connection.execute(text(sql), datos) if usar_postgresql(db_path) else connection.execute(sql, datos)
        if usar_postgresql(db_path):
            connection.commit()


def sembrar_operadores_y_usuarios(db_path=None):
    crear_tablas(db_path)
    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            usuarios = [
                ("admin", hashlib.sha256("admin123".encode()).hexdigest(), "admin"),
                ("planta", hashlib.sha256("planta123".encode()).hexdigest(), "planta"),
            ]
            connection.execute(text("DELETE FROM operadores"))
            connection.execute(text("""INSERT INTO operadores
                (codigo, nombre_completo, area, activo)
                VALUES (:codigo, :nombre, :area, TRUE)"""), [
                {"codigo":"EB","nombre":"Edwar Beltrán","area":"Granulación / Molienda"},
                {"codigo":"LF","nombre":"Luis Felipe","area":"Granulación / Molienda"},
            ])
            for username, password_hash, rol in usuarios:
                connection.execute(text("""INSERT INTO usuarios (username, password_hash, rol)
                    VALUES (:username, :password_hash, :rol)
                    ON CONFLICT (username) DO NOTHING"""),
                    {"username":username, "password_hash":password_hash, "rol":rol})
            connection.commit()
        else:
            connection.execute("DELETE FROM operadores")
            connection.executemany(
                "INSERT INTO operadores (codigo, nombre_completo, area, activo) VALUES (?, ?, ?, 1)",
                [
                    ("EB","Edwar Beltrán","Granulación / Molienda"),
                    ("LF","Luis Felipe","Granulación / Molienda"),
                ],
            )
            usuarios = [
                ("admin", hashlib.sha256("admin123".encode()).hexdigest(), "admin"),
                ("planta", hashlib.sha256("planta123".encode()).hexdigest(), "planta"),
            ]
            for usuario in usuarios:
                connection.execute(
                    "INSERT OR IGNORE INTO usuarios (username, password_hash, rol) VALUES (?, ?, ?)",
                    usuario,
                )


def autenticar_usuario(username, password, db_path=None):
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            fila = connection.execute(
                text("SELECT rol FROM usuarios WHERE username=:u AND password_hash=:p"),
                {"u": username, "p": password_hash},
            ).first()
        else:
            fila = connection.execute(
                "SELECT rol FROM usuarios WHERE username=? AND password_hash=?",
                (username, password_hash),
            ).fetchone()
        return dict(fila._mapping) if fila is not None and hasattr(fila, "_mapping") else (
            {"rol": fila[0]} if fila is not None else None
        )


def listar_operadores(area=None, db_path=None):
    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            if area:
                filas = connection.execute(
                    text("""SELECT * FROM operadores
                            WHERE activo=TRUE
                              AND (area=:area OR area='Todas' OR area='Granulación / Molienda')
                            ORDER BY nombre_completo"""),
                    {"area": area},
                ).mappings().all()
            else:
                filas = connection.execute(
                    text("SELECT * FROM operadores WHERE activo=TRUE ORDER BY nombre_completo")
                ).mappings().all()
            return [dict(fila) for fila in filas]
        query = "SELECT * FROM operadores WHERE activo=1"
        params = []
        if area:
            query += " AND (area=? OR area='Todas' OR area='Granulación / Molienda')"
            params.append(area)
        query += " ORDER BY nombre_completo"
        return [dict(fila) for fila in connection.execute(query, params).fetchall()]


def agregar_operador(codigo, nombre_completo, area, db_path=None):
    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            connection.execute(text("""INSERT INTO operadores
                (codigo, nombre_completo, area, activo)
                VALUES (:codigo, :nombre, :area, TRUE)
                ON CONFLICT (codigo) DO NOTHING"""),
                {"codigo":codigo, "nombre":nombre_completo, "area":area})
            connection.commit()
        else:
            connection.execute(
                "INSERT OR IGNORE INTO operadores (codigo, nombre_completo, area, activo) VALUES (?, ?, ?, 1)",
                (codigo, nombre_completo, area),
            )


def guardar_molienda(datos, db_path=None):
    datos = dict(datos)
    datos.setdefault("big_bags", 0)
    datos.setdefault("mineral_bruto", datos.get("materia_prima", ""))
    datos.setdefault("densidad_aparente", 0)
    datos.setdefault("malla_control", "")
    with get_connection(db_path) as connection:
        sql = """INSERT INTO produccion_molienda
            (fecha, turno, numero_lote, operador, materia_prima, entrada_kg, molido_kg,
             merma_kg, rendimiento_pct, hora_inicio, hora_fin, observaciones, big_bags,
             mineral_bruto, densidad_aparente, malla_control)
            VALUES (:fecha, :turno, :numero_lote, :operador, :materia_prima, :entrada_kg,
                    :molido_kg, :merma_kg, :rendimiento_pct, :hora_inicio, :hora_fin,
                    :observaciones, :big_bags, :mineral_bruto, :densidad_aparente, :malla_control)"""
        connection.execute(text(sql), datos) if usar_postgresql(db_path) else connection.execute(sql, datos)
        if usar_postgresql(db_path):
            connection.commit()


def listar_molienda(db_path=None):
    with get_connection(db_path) as connection:
        query = "SELECT * FROM produccion_molienda ORDER BY fecha DESC, id DESC"
        if usar_postgresql(db_path):
            filas = connection.execute(text(query)).mappings().all()
            return [dict(fila) for fila in filas]
        return [dict(fila) for fila in connection.execute(query).fetchall()]


def sincronizar_historial_molienda(filas_originales, filas_editadas, db_path=None):
    """Persiste altas, cambios y eliminaciones; recalcula merma y porcentaje."""
    ids_originales = {
        int(fila["id"]) for fila in filas_originales if fila.get("id") is not None
    }
    ids_presentes = set()
    numericos = (
        "kg_bruto", "kg_fino", "big_bags", "densidad_aparente",
    )

    with get_connection(db_path) as connection:
        for fila in filas_editadas:
            datos = dict(fila)
            fecha = str(datos.get("fecha") or "")
            if len(fecha) < 10:
                continue
            kg_bruto = float(datos.get("kg_bruto") or datos.get("entrada_kg") or 0)
            kg_fino = float(datos.get("kg_fino") or datos.get("molido_kg") or 0)
            merma, merma_pct = calcular_merma_molienda(kg_bruto, kg_fino)
            big_bags = int(datos.get("big_bags") or 0)
            datos.update({
                "entrada_kg": kg_bruto,
                "molido_kg": kg_fino,
                "merma_kg": merma,
                "rendimiento_pct": merma_pct,
                "big_bags": big_bags,
                "mineral_bruto": datos.get("mineral_bruto") or datos.get("materia_prima") or "",
                "densidad_aparente": float(datos.get("densidad_aparente") or 0),
                "malla_control": datos.get("malla_control") or "",
                "numero_lote": datos.get("numero_lote") or datos.get("N° de lote") or "",
                "observaciones": datos.get("observaciones") or "",
                "turno": datos.get("turno") or "Mañana",
                "operador": datos.get("operador") or "",
            })

            id_valor = datos.get("id")
            try:
                id_valor = int(id_valor) if id_valor not in (None, "") else None
            except (TypeError, ValueError):
                id_valor = None
            campos = (
                "fecha", "turno", "numero_lote", "operador", "mineral_bruto",
                "entrada_kg", "molido_kg", "merma_kg", "rendimiento_pct",
                "big_bags", "densidad_aparente", "malla_control",
                "hora_inicio", "hora_fin", "observaciones",
            )
            parametros = {campo: datos.get(campo) for campo in campos}
            if id_valor is not None:
                ids_presentes.add(id_valor)
                parametros["id"] = id_valor
                if usar_postgresql(db_path):
                    asignaciones = ", ".join(f"{campo} = :{campo}" for campo in campos)
                    connection.execute(
                        text(f"UPDATE produccion_molienda SET {asignaciones} WHERE id = :id"),
                        parametros,
                    )
                else:
                    asignaciones = ", ".join(f"{campo} = ?" for campo in campos)
                    connection.execute(
                        f"UPDATE produccion_molienda SET {asignaciones} WHERE id = ?",
                        [parametros[campo] for campo in campos] + [id_valor],
                    )
            else:
                parametros["materia_prima"] = datos.get("mineral_bruto") or datos.get("materia_prima") or ""
                if usar_postgresql(db_path):
                    connection.execute(text("""
                        INSERT INTO produccion_molienda
                        (fecha, turno, numero_lote, operador, materia_prima, entrada_kg, molido_kg,
                         merma_kg, rendimiento_pct, hora_inicio, hora_fin, observaciones, big_bags,
                         mineral_bruto, densidad_aparente, malla_control)
                        VALUES (:fecha, :turno, :numero_lote, :operador, :materia_prima, :entrada_kg,
                                :molido_kg, :merma_kg, :rendimiento_pct, :hora_inicio, :hora_fin,
                                :observaciones, :big_bags, :mineral_bruto, :densidad_aparente, :malla_control)
                    """), parametros)
                else:
                    connection.execute("""
                        INSERT INTO produccion_molienda
                        (fecha, turno, numero_lote, operador, materia_prima, entrada_kg, molido_kg,
                         merma_kg, rendimiento_pct, hora_inicio, hora_fin, observaciones, big_bags,
                         mineral_bruto, densidad_aparente, malla_control)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        parametros["fecha"], parametros["turno"], parametros["numero_lote"],
                        parametros["operador"], parametros["materia_prima"], parametros["entrada_kg"],
                        parametros["molido_kg"], parametros["merma_kg"], parametros["rendimiento_pct"],
                        parametros["hora_inicio"], parametros["hora_fin"], parametros["observaciones"],
                        parametros["big_bags"], parametros["mineral_bruto"],
                        parametros["densidad_aparente"], parametros["malla_control"],
                    ))

        eliminados = ids_originales - ids_presentes
        for id_eliminado in eliminados:
            if usar_postgresql(db_path):
                connection.execute(text("DELETE FROM produccion_molienda WHERE id = :id"), {"id": id_eliminado})
            else:
                connection.execute("DELETE FROM produccion_molienda WHERE id = ?", (id_eliminado,))
        if usar_postgresql(db_path):
            connection.commit()
    return len(ids_presentes), len(ids_originales - ids_presentes)


def listar_recepciones(mes=None, tipo_nucleo=None, db_path=None):
    clauses = []
    params = {}
    if usar_postgresql(db_path):
        if mes:
            clauses.append("mes = :mes")
            params["mes"] = mes
        if tipo_nucleo and tipo_nucleo != "Todos":
            clauses.append("tipo_nucleo = :tipo_nucleo")
            params["tipo_nucleo"] = tipo_nucleo
    else:
        sqlite_params = []
        if mes:
            clauses.append("mes = ?")
            sqlite_params.append(mes)
        if tipo_nucleo and tipo_nucleo != "Todos":
            clauses.append("tipo_nucleo = ?")
            sqlite_params.append(tipo_nucleo)
        params = sqlite_params
    query = "SELECT * FROM recepciones_almacen"
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY fecha DESC, id DESC"
    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            rows = connection.execute(text(query), params).mappings().all()
            return [dict(row) for row in rows]
        rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def listar_consumos(tipo_nucleo=None, mes=None, db_path=None):
    clauses = []
    params = {}
    if usar_postgresql(db_path):
        if tipo_nucleo:
            clauses.append("tipo_nucleo = :tipo_nucleo")
            params["tipo_nucleo"] = tipo_nucleo
        if mes:
            clauses.append("mes = :mes")
            params["mes"] = mes
    else:
        sqlite_params = []
        if tipo_nucleo:
            clauses.append("tipo_nucleo = ?")
            sqlite_params.append(tipo_nucleo)
        if mes:
            clauses.append("mes = ?")
            sqlite_params.append(mes)
        params = sqlite_params
    query = "SELECT * FROM consumo_materias_primas"
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY fecha DESC, id DESC"
    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            rows = connection.execute(text(query), params).mappings().all()
            return [dict(row) for row in rows]
        rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def listar_produccion(db_path=None):
    with get_connection(db_path) as connection:
        query = "SELECT * FROM produccion_turno ORDER BY fecha DESC, id DESC"
        if usar_postgresql(db_path):
            rows = connection.execute(text(query)).mappings().all()
        else:
            rows = connection.execute(query).fetchall()
        return [dict(row) for row in rows]


def sincronizar_historial_granulacion(filas_originales, filas_editadas, db_path=None):
    """Persiste el historial de Granulación recalculando totales y porcentajes."""
    ids_originales = {
        int(fila["id"]) for fila in filas_originales if fila.get("id") is not None
    }
    ids_presentes = set()

    with get_connection(db_path) as connection:
        for fila in filas_editadas:
            datos = dict(fila)
            fecha = str(datos.get("fecha") or "")
            if len(fecha) < 10:
                continue
            estandar = float(datos.get("producto_estandar_kg") or 0)
            fino = float(datos.get("fino_kg") or 0)
            grueso = float(datos.get("grueso_kg") or 0)
            total = calcular_total_salida(estandar, fino, grueso)
            porcentajes = calcular_porcentajes_produccion(estandar, fino, grueso)
            datos.update({
                "num_formato": datos.get("numero_lote") or datos.get("N° de lote") or datos.get("num_formato") or "",
                "temp_quemador_c": float(datos.get("temp_quemador_c") or 0),
                "producto_estandar_kg": estandar,
                "fino_kg": fino,
                "grueso_kg": grueso,
                "total_salida_kg": total,
                "observaciones": datos.get("observaciones") or "",
                "hora_inicio": datos.get("hora_inicio") or "06:00",
                "hora_fin": datos.get("hora_fin") or "14:00",
                "operador": datos.get("operador") or "",
                "tipo_nucleo": datos.get("tipo_nucleo") or "Núcleo 3",
                "turno": datos.get("turno") or "Mañana",
                "firma_operador": datos.get("firma_operador") or "",
                "firma_supervisor": datos.get("firma_supervisor") or "",
            })

            id_valor = datos.get("id")
            try:
                id_valor = int(id_valor) if id_valor not in (None, "") else None
            except (TypeError, ValueError):
                id_valor = None
            campos = (
                "num_formato", "fecha", "turno", "tipo_nucleo", "operador",
                "hora_inicio", "hora_fin", "temp_quemador_c",
                "producto_estandar_kg", "fino_kg", "grueso_kg",
                "total_salida_kg", "observaciones", "firma_operador", "firma_supervisor",
            )
            parametros = {campo: datos.get(campo) for campo in campos}
            if id_valor is not None:
                ids_presentes.add(id_valor)
                parametros["id"] = id_valor
                if usar_postgresql(db_path):
                    asignaciones = ", ".join(f"{campo} = :{campo}" for campo in campos)
                    connection.execute(
                        text(f"UPDATE produccion_turno SET {asignaciones} WHERE id = :id"),
                        parametros,
                    )
                else:
                    asignaciones = ", ".join(f"{campo} = ?" for campo in campos)
                    connection.execute(
                        f"UPDATE produccion_turno SET {asignaciones} WHERE id = ?",
                        [parametros[campo] for campo in campos] + [id_valor],
                    )
            else:
                if usar_postgresql(db_path):
                    connection.execute(text("""
                        INSERT INTO produccion_turno
                        (num_formato, fecha, turno, tipo_nucleo, operador, hora_inicio,
                         hora_fin, temp_quemador_c, producto_estandar_kg, fino_kg, grueso_kg,
                         total_salida_kg, observaciones, firma_operador, firma_supervisor)
                        VALUES (:num_formato, :fecha, :turno, :tipo_nucleo, :operador,
                                :hora_inicio, :hora_fin, :temp_quemador_c,
                                :producto_estandar_kg, :fino_kg, :grueso_kg,
                                :total_salida_kg, :observaciones, :firma_operador, :firma_supervisor)
                    """), parametros)
                else:
                    connection.execute("""
                        INSERT INTO produccion_turno
                        (num_formato, fecha, turno, tipo_nucleo, operador, hora_inicio,
                         hora_fin, temp_quemador_c, producto_estandar_kg, fino_kg, grueso_kg,
                         total_salida_kg, observaciones, firma_operador, firma_supervisor)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        parametros["num_formato"], parametros["fecha"], parametros["turno"],
                        parametros["tipo_nucleo"], parametros["operador"], parametros["hora_inicio"],
                        parametros["hora_fin"], parametros["temp_quemador_c"],
                        parametros["producto_estandar_kg"], parametros["fino_kg"],
                        parametros["grueso_kg"], parametros["total_salida_kg"],
                        parametros["observaciones"], parametros["firma_operador"],
                        parametros["firma_supervisor"],
                    ))

        eliminados = ids_originales - ids_presentes
        for id_eliminado in eliminados:
            if usar_postgresql(db_path):
                connection.execute(text("DELETE FROM produccion_turno WHERE id = :id"), {"id": id_eliminado})
            else:
                connection.execute("DELETE FROM produccion_turno WHERE id = ?", (id_eliminado,))
        if usar_postgresql(db_path):
            connection.commit()
    return len(ids_presentes), len(ids_originales - ids_presentes)


def reiniciar_datos_produccion(db_path=None):
    """Vacía todas las tablas operativas sin borrar usuarios ni operadores."""
    crear_tablas(db_path)
    tablas = (
        "recepciones_almacen",
        "consumo_materias_primas",
        "produccion_turno",
        "produccion_molienda",
    )
    with get_connection(db_path) as connection:
        for tabla in tablas:
            if usar_postgresql(db_path):
                connection.execute(text(f'DELETE FROM "{tabla}"'))
            else:
                connection.execute(f'DELETE FROM "{tabla}"')
        if usar_postgresql(db_path):
            connection.commit()
    if db_path is None:
        RESET_MARKER.write_text("reiniciado", encoding="utf-8")


def guardar_filas_editadas(tabla, filas_originales, filas_editadas,
                           columnas_permitidas, db_path=None):
    """
    Actualiza filas existentes y elimina las filas que desaparecieron.
    Las filas nuevas se devuelven al llamador para que el formulario decida.
    """
    tablas_permitidas = {
        "recepciones_almacen",
        "consumo_materias_primas",
        "produccion_turno",
        "produccion_molienda",
    }
    if tabla not in tablas_permitidas:
        raise ValueError("Tabla no permitida para edición.")

    ids_originales = {
        int(fila["id"]) for fila in filas_originales
        if fila.get("id") is not None
    }
    ids_editados = {
        int(fila["id"]) for fila in filas_editadas
        if fila.get("id") is not None
    }
    ids_eliminados = ids_originales - ids_editados

    with get_connection(db_path) as connection:
        for fila in filas_editadas:
            id_registro = fila.get("id")
            if id_registro is None:
                continue
            valores = {
                columna: fila.get(columna)
                for columna in columnas_permitidas
                if columna in fila
            }
            nombre_columna_lote = "N° de lote"
            if nombre_columna_lote in fila:
                valores["num_formato"] = fila[nombre_columna_lote]
            columnas_reales = {
                "recepciones_almacen": {
                    "id","num_formato","mes","fecha","turno","tipo_nucleo","materia_prima",
                    "unidad","cantidad_solicitada","cantidad_recibida","lote_remision",
                    "entrega_almacen","recibe_granulacion","observaciones",
                    "fecha_solicitud","fecha_entrega","estado","solicitado_por",
                },
                "consumo_materias_primas": {
                    "id","mes","fecha","tipo_nucleo","carbonato_calcio_kg","dolomita_kg",
                    "melaza_kg","lignosulfonato_kg","oxido_magnesio_kg","yeso_kg","agua_l","observaciones",
                },
                "produccion_turno": {
                    "id","num_formato","fecha","turno","tipo_nucleo","operador","hora_inicio",
                    "hora_fin","temp_quemador_c","producto_estandar_kg","fino_kg","grueso_kg",
                    "total_salida_kg","observaciones","firma_operador","firma_supervisor",
                },
                "produccion_molienda": {
                    "id","fecha","turno","numero_lote","operador","materia_prima","entrada_kg",
                    "molido_kg","merma_kg","rendimiento_pct","hora_inicio","hora_fin","observaciones","big_bags",
                },
            }
            valores = {
                columna: valor
                for columna, valor in valores.items()
                if columna in columnas_reales[tabla]
            }
            if not valores:
                continue
            asignaciones = ", ".join(
                f'"{columna}" = :{columna}' for columna in valores
            )
            parametros = dict(valores)
            parametros["id_registro"] = int(id_registro)
            if usar_postgresql(db_path):
                connection.execute(
                    text(f'UPDATE "{tabla}" SET {asignaciones} WHERE id = :id_registro'),
                    parametros,
                )
            else:
                asignaciones_sql = ", ".join(
                    f'"{columna}" = ?' for columna in valores
                )
                connection.execute(
                    f'UPDATE "{tabla}" SET {asignaciones_sql} WHERE id = ?',
                    list(valores.values()) + [int(id_registro)],
                )

        for id_registro in ids_eliminados:
            if usar_postgresql(db_path):
                connection.execute(
                    text(f'DELETE FROM "{tabla}" WHERE id = :id_registro'),
                    {"id_registro": id_registro},
                )
            else:
                connection.execute(
                    f'DELETE FROM "{tabla}" WHERE id = ?',
                    (id_registro,),
                )
        if usar_postgresql(db_path):
            connection.commit()
    return sorted(ids_eliminados)


def eliminar_por_id(tabla, id_registro, db_path=None):
    """Elimina un registro por ID permitiendo únicamente las tablas operativas."""
    tablas_permitidas = {
        "recepciones_almacen",
        "consumo_materias_primas",
        "produccion_turno",
        "produccion_molienda",
    }
    if tabla not in tablas_permitidas:
        raise ValueError("Tabla no permitida para eliminación.")

    with get_connection(db_path) as connection:
        if usar_postgresql(db_path):
            connection.execute(
                text(f'DELETE FROM "{tabla}" WHERE id = :id_registro'),
                {"id_registro": int(id_registro)},
            )
            connection.commit()
        else:
            connection.execute(
                f'DELETE FROM "{tabla}" WHERE id = ?',
                (int(id_registro),),
            )


def filtrar_registros(registros, filtros):
    """Aplica filtros exactos a una lista antes de construir la exportación CSV."""
    resultado = list(registros)
    for campo, valor in filtros.items():
        if not valor:
            continue
        if campo == "mes":
            resultado = [
                fila for fila in resultado
                if str(fila.get("mes") or str(fila.get("fecha", ""))[:7]) == str(valor)
            ]
        else:
            resultado = [
                fila for fila in resultado
                if str(fila.get(campo, "")) == str(valor)
            ]
    return resultado
