"""Acceso a datos con PostgreSQL permanente y respaldo SQLite local."""

import os
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, text


DB_NAME = "granulacion_planta.db"
DB_PATH = Path(__file__).resolve().parent / DB_NAME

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


def sembrar_datos_demo(db_path=None):
    """Inserta dos registros por tabla solo cuando la tabla esta vacia."""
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
    with get_connection(db_path) as connection:
        sql = """INSERT INTO recepciones_almacen
            (num_formato, mes, fecha, turno, tipo_nucleo, materia_prima, unidad,
             cantidad_solicitada, cantidad_recibida, lote_remision, entrega_almacen,
             recibe_granulacion, observaciones, fecha_solicitud, fecha_entrega)
            VALUES (:num_formato, :mes, :fecha, :turno, :tipo_nucleo, :materia_prima,
                    :unidad, :cantidad_solicitada, :cantidad_recibida, :lote_remision,
                    :entrega_almacen, :recibe_granulacion, :observaciones,
                    :fecha_solicitud, :fecha_entrega)"""
        connection.execute(text(sql), datos) if usar_postgresql(db_path) else connection.execute(sql, datos)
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


def eliminar_por_id(tabla, id_registro, db_path=None):
    """Elimina un registro por ID permitiendo únicamente las tablas operativas."""
    tablas_permitidas = {
        "recepciones_almacen",
        "consumo_materias_primas",
        "produccion_turno",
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
