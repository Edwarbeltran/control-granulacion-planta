"""Acceso a datos SQLite para la aplicacion de granulation."""

from pathlib import Path
import sqlite3


DB_NAME = "granulacion_planta.db"
DB_PATH = Path(__file__).resolve().parent / DB_NAME


def get_connection(db_path=None):
    """Abre una conexion SQLite y activa las restricciones de clave foranea."""
    path = DB_PATH if db_path is None else Path(db_path)
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def crear_tablas(db_path=None):
    """Crea las tablas operativas si no existen."""
    with get_connection(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS recepciones_almacen (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                num_formato TEXT NOT NULL,
                mes TEXT NOT NULL,
                fecha TEXT NOT NULL,
                turno TEXT NOT NULL,
                tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                materia_prima TEXT NOT NULL,
                unidad TEXT NOT NULL CHECK (unidad IN ('kg', 'L', 'bultos')),
                cantidad_solicitada REAL NOT NULL,
                cantidad_recibida REAL NOT NULL,
                lote_remision TEXT,
                entrega_almacen TEXT,
                recibe_granulacion TEXT,
                observaciones TEXT
            );

            CREATE TABLE IF NOT EXISTS consumo_materias_primas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mes TEXT NOT NULL,
                fecha TEXT NOT NULL,
                tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                carbonato_calcio_kg REAL NOT NULL DEFAULT 0,
                dolomita_kg REAL NOT NULL DEFAULT 0,
                melaza_kg REAL NOT NULL DEFAULT 0,
                lignosulfonato_kg REAL NOT NULL DEFAULT 0,
                oxido_magnesio_kg REAL NOT NULL DEFAULT 0,
                yeso_kg REAL NOT NULL DEFAULT 0,
                agua_l REAL NOT NULL DEFAULT 0,
                observaciones TEXT
            );

            CREATE TABLE IF NOT EXISTS produccion_turno (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                num_formato TEXT NOT NULL,
                fecha TEXT NOT NULL,
                turno TEXT NOT NULL CHECK (turno IN ('Mañana', 'Tarde', 'Noche')),
                tipo_nucleo TEXT NOT NULL CHECK (tipo_nucleo IN ('Núcleo 3', 'Núcleo 5')),
                operador TEXT NOT NULL,
                hora_inicio TEXT NOT NULL,
                hora_fin TEXT NOT NULL,
                temp_quemador_c REAL NOT NULL,
                producto_estandar_kg REAL NOT NULL,
                fino_kg REAL NOT NULL,
                grueso_kg REAL NOT NULL,
                total_salida_kg REAL NOT NULL,
                observaciones TEXT,
                firma_operador TEXT,
                firma_supervisor TEXT
            );
            """
        )


def sembrar_datos_demo(db_path=None):
    """Inserta dos registros por tabla solo cuando la tabla esta vacia."""
    crear_tablas(db_path)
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


def calcular_total_mezclado_nucleo_3(carbonato, melaza, lignosulfonato, oxido, yeso, agua):
    """Calcula el total mezclado registrado para el Núcleo 3."""
    return sum(float(valor) for valor in
               (carbonato, melaza, lignosulfonato, oxido, yeso, agua))


def calcular_total_mezclado_nucleo_5(dolomita, melaza, lignosulfonato, oxido, yeso, agua):
    """Calcula el total mezclado registrado para el Núcleo 5."""
    return sum(float(valor) for valor in
               (dolomita, melaza, lignosulfonato, oxido, yeso, agua))


def guardar_recepcion(datos, db_path=None):
    with get_connection(db_path) as connection:
        connection.execute(
            """INSERT INTO recepciones_almacen
            (num_formato, mes, fecha, turno, tipo_nucleo, materia_prima, unidad,
             cantidad_solicitada, cantidad_recibida, lote_remision, entrega_almacen,
             recibe_granulacion, observaciones)
            VALUES (:num_formato, :mes, :fecha, :turno, :tipo_nucleo, :materia_prima,
                    :unidad, :cantidad_solicitada, :cantidad_recibida, :lote_remision,
                    :entrega_almacen, :recibe_granulacion, :observaciones)""",
            datos,
        )


def guardar_consumo(datos, db_path=None):
    with get_connection(db_path) as connection:
        connection.execute(
            """INSERT INTO consumo_materias_primas
            (mes, fecha, tipo_nucleo, carbonato_calcio_kg, dolomita_kg,
             melaza_kg, lignosulfonato_kg, oxido_magnesio_kg, yeso_kg,
             agua_l, observaciones)
            VALUES (:mes, :fecha, :tipo_nucleo, :carbonato_calcio_kg,
                    :dolomita_kg, :melaza_kg, :lignosulfonato_kg,
                    :oxido_magnesio_kg, :yeso_kg, :agua_l, :observaciones)""",
            datos,
        )


def guardar_produccion(datos, db_path=None):
    with get_connection(db_path) as connection:
        connection.execute(
            """INSERT INTO produccion_turno
            (num_formato, fecha, turno, tipo_nucleo, operador, hora_inicio,
             hora_fin, temp_quemador_c, producto_estandar_kg, fino_kg, grueso_kg,
             total_salida_kg, observaciones, firma_operador, firma_supervisor)
            VALUES (:num_formato, :fecha, :turno, :tipo_nucleo, :operador,
                    :hora_inicio, :hora_fin, :temp_quemador_c,
                    :producto_estandar_kg, :fino_kg, :grueso_kg,
                    :total_salida_kg, :observaciones, :firma_operador,
                    :firma_supervisor)""",
            datos,
        )


def listar_recepciones(mes=None, tipo_nucleo=None, db_path=None):
    clauses = []
    params = []
    if mes:
        clauses.append("mes = ?")
        params.append(mes)
    if tipo_nucleo and tipo_nucleo != "Todos":
        clauses.append("tipo_nucleo = ?")
        params.append(tipo_nucleo)
    query = "SELECT * FROM recepciones_almacen"
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY fecha DESC, id DESC"
    with get_connection(db_path) as connection:
        return [dict(row) for row in connection.execute(query, params).fetchall()]


def listar_consumos(tipo_nucleo=None, mes=None, db_path=None):
    clauses = []
    params = []
    if tipo_nucleo:
        clauses.append("tipo_nucleo = ?")
        params.append(tipo_nucleo)
    if mes:
        clauses.append("mes = ?")
        params.append(mes)
    query = "SELECT * FROM consumo_materias_primas"
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY fecha DESC, id DESC"
    with get_connection(db_path) as connection:
        return [dict(row) for row in connection.execute(query, params).fetchall()]


def listar_produccion(db_path=None):
    with get_connection(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM produccion_turno ORDER BY fecha DESC, id DESC"
        ).fetchall()
        return [dict(row) for row in rows]
