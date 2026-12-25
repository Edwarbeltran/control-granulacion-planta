import sqlite3

import pytest

import database


@pytest.fixture
def db_temporal(tmp_path):
    return tmp_path / "pruebas.db"


def test_calculo_total_salida():
    assert database.calcular_total_salida(750, 85, 65) == pytest.approx(900)


def test_diferencia_recepcion():
    assert database.calcular_diferencia_recepcion(1000, 980) == -20
    assert database.calcular_diferencia_recepcion(800, 800) == 0


def test_guardar_consumo_nucleo_3(db_temporal):
    database.crear_tablas(db_temporal)
    datos = {
        "mes": "2026-12",
        "fecha": "2026-12-25",
        "tipo_nucleo": "Núcleo 3",
        "carbonato_calcio_kg": 600,
        "dolomita_kg": 0,
        "melaza_kg": 80,
        "lignosulfonato_kg": 20,
        "oxido_magnesio_kg": 15,
        "yeso_kg": 30,
        "agua_l": 100,
        "observaciones": "Prueba Núcleo 3",
    }
    database.guardar_consumo(datos, db_temporal)

    with sqlite3.connect(db_temporal) as connection:
        fila = connection.execute(
            "SELECT tipo_nucleo, carbonato_calcio_kg, agua_l "
            "FROM consumo_materias_primas"
        ).fetchone()
    assert fila == ("Núcleo 3", 600, 100)


def test_guardar_consumo_nucleo_5(db_temporal):
    database.crear_tablas(db_temporal)
    datos = {
        "mes": "2026-12",
        "fecha": "2026-12-25",
        "tipo_nucleo": "Núcleo 5",
        "carbonato_calcio_kg": 0,
        "dolomita_kg": 650,
        "melaza_kg": 70,
        "lignosulfonato_kg": 18,
        "oxido_magnesio_kg": 12,
        "yeso_kg": 25,
        "agua_l": 120,
        "observaciones": "Prueba Núcleo 5",
    }
    database.guardar_consumo(datos, db_temporal)

    with sqlite3.connect(db_temporal) as connection:
        fila = connection.execute(
            "SELECT tipo_nucleo, dolomita_kg, agua_l "
            "FROM consumo_materias_primas"
        ).fetchone()
    assert fila == ("Núcleo 5", 650, 120)


def test_eliminar_por_id(db_temporal):
    database.crear_tablas(db_temporal)
    datos = {
        "mes": "2026-12",
        "fecha": "2026-12-25",
        "tipo_nucleo": "Núcleo 3",
        "carbonato_calcio_kg": 600,
        "dolomita_kg": 0,
        "melaza_kg": 80,
        "lignosulfonato_kg": 20,
        "oxido_magnesio_kg": 15,
        "yeso_kg": 30,
        "agua_l": 100,
        "observaciones": "Registro para eliminar",
    }
    database.guardar_consumo(datos, db_temporal)
    registros = database.listar_consumos(tipo_nucleo="Núcleo 3", db_path=db_temporal)
    id_registro = registros[0]["id"]

    database.eliminar_por_id("consumo_materias_primas", id_registro, db_temporal)

    assert database.listar_consumos(tipo_nucleo="Núcleo 3", db_path=db_temporal) == []


def test_filtrado_previo_a_exportar():
    registros = [
        {"id": 1, "fecha": "2026-12-20", "turno": "Mañana", "tipo_nucleo": "Núcleo 3"},
        {"id": 2, "fecha": "2026-12-21", "turno": "Noche", "tipo_nucleo": "Núcleo 5"},
        {"id": 3, "fecha": "2026-11-10", "turno": "Mañana", "tipo_nucleo": "Núcleo 3"},
    ]

    filtrados = database.filtrar_registros(
        registros,
        {"mes": "2026-12", "turno": "Mañana", "tipo_nucleo": "Núcleo 3"},
    )

    assert filtrados == [registros[0]]


def test_porcentajes_produccion():
    porcentajes = database.calcular_porcentajes_produccion(750, 85, 65)
    assert porcentajes["% Estándar"] == pytest.approx(83.333333, abs=0.001)
    assert porcentajes["% Fino"] == pytest.approx(9.444444, abs=0.001)
    assert porcentajes["% Grueso"] == pytest.approx(7.222222, abs=0.001)


def test_materias_primas_dinamicas_por_nucleo():
    composicion_n3 = database.COMPOSICION_NUCLEOS["Núcleo 3"]
    composicion_n5 = database.COMPOSICION_NUCLEOS["Núcleo 5"]

    etiquetas_n3 = [etiqueta for _, etiqueta in composicion_n3]
    etiquetas_n5 = [etiqueta for _, etiqueta in composicion_n5]

    assert "Carbonato de calcio (kg)" in etiquetas_n3
    assert "Dolomita (kg)" not in etiquetas_n3
    assert "Dolomita (kg)" in etiquetas_n5
    assert "Carbonato de calcio (kg)" not in etiquetas_n5
