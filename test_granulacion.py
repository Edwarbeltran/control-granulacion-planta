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


def test_saldo_inventario_almacen():
    recepciones = [
        {"materia_prima": "Carbonato de calcio", "cantidad_recibida": 1000},
        {"materia_prima": "Dolomita", "cantidad_recibida": 800},
    ]
    consumos = [
        {"carbonato_calcio_kg": 620, "dolomita_kg": 680},
    ]
    saldos = database.calcular_saldo_almacen(recepciones, consumos)
    assert saldos["Carbonato de calcio"] == 380
    assert saldos["Dolomita"] == 120


def test_solicitud_multiple_guarda_varias_materias(db_temporal):
    database.crear_tablas(db_temporal)
    solicitudes = [
        {"materia_prima": "Carbonato de calcio", "cantidad_solicitada": 500, "cantidad_recibida": 480},
        {"materia_prima": "Melaza", "cantidad_solicitada": 100, "cantidad_recibida": 100},
    ]
    for item in solicitudes:
        database.guardar_recepcion({
            "num_formato": "LOTE-TEST", "mes": "2026-12", "fecha": "2026-12-25",
            "turno": "Mañana", "tipo_nucleo": "Núcleo 3",
            "materia_prima": item["materia_prima"], "unidad": "kg",
            "cantidad_solicitada": item["cantidad_solicitada"],
            "cantidad_recibida": item["cantidad_recibida"],
            "lote_remision": "", "entrega_almacen": "Almacén",
            "recibe_granulacion": "Granulación", "observaciones": "Solicitud múltiple",
            "fecha_solicitud": "2026-12-25", "fecha_entrega": "2026-12-25",
        }, db_temporal)

    registros = database.listar_recepciones(db_path=db_temporal)
    assert len(registros) == 2
    assert {r["materia_prima"] for r in registros} == {"Carbonato de calcio", "Melaza"}


def test_calculo_molienda():
    merma, porcentaje_merma = database.calcular_merma_molienda(1000, 920)
    assert merma == 80
    assert porcentaje_merma == pytest.approx(8)
    assert database.calcular_peso_promedio_big_bag(920, 10) == 92
    assert database.calcular_peso_promedio_big_bag(920, 0) == 0


def test_guardar_molienda(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_molienda({
        "fecha": "2026-12-25", "turno": "Mañana", "numero_lote": "ML-001",
        "operador": "EB - Edwar Beltrán", "materia_prima": "Dolomita",
        "entrada_kg": 1000, "molido_kg": 920, "merma_kg": 80,
        "rendimiento_pct": 8, "hora_inicio": "06:00", "hora_fin": "14:00",
        "observaciones": "Prueba", "big_bags": 10,
    }, db_temporal)
    registros_molienda = database.listar_molienda(db_temporal)
    assert len(registros_molienda) == 1
    assert registros_molienda[0]["big_bags"] == 10


def test_autenticacion_sha256(db_temporal):
    database.sembrar_operadores_y_usuarios(db_temporal)
    assert database.autenticar_usuario("admin", "admin123", db_temporal)["rol"] == "admin"
    assert database.autenticar_usuario("planta", "planta123", db_temporal)["rol"] == "planta"
    assert database.autenticar_usuario("planta", "incorrecta", db_temporal) is None


def test_limpiar_texto_pdf():
    from app_granulacion import limpiar_texto_pdf, pdf_bytes
    texto = "SOLICITUD – Molienda — Niño 🏭 áéíóú"
    limpio = limpiar_texto_pdf(texto)
    assert "–" not in limpio
    assert "—" not in limpio
    assert "🏭" not in limpio
    limpio.encode("latin-1")

    import pandas as pd
    pdf = pdf_bytes(pd.DataFrame([{"Descripción": texto}]), "Informe – Producción")
    assert isinstance(pdf, bytes)
    assert len(pdf) > 100


def test_flujo_solicitud_recepcion_consumo(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_solicitud_multiples(
        "LOTE-FLUJO",
        "Núcleo 3",
        "2026-12-25",
        "Operador Planta",
        {"Carbonato de calcio": 1000, "Melaza": 200},
        db_temporal,
    )
    pendientes = [
        r for r in database.listar_recepciones(db_path=db_temporal)
        if r.get("estado") == "Solicitado"
    ]
    assert len(pendientes) == 2

    database.recibir_solicitud(
        "LOTE-FLUJO",
        {"Carbonato de calcio": 980, "Melaza": 190},
        "2026-12-26",
        "Almacén",
        "Granulación",
        db_temporal,
    )
    database.guardar_consumo({
        "mes": "2026-12", "fecha": "2026-12-26", "tipo_nucleo": "Núcleo 3",
        "carbonato_calcio_kg": 500, "dolomita_kg": 0, "melaza_kg": 100,
        "lignosulfonato_kg": 0, "oxido_magnesio_kg": 0, "yeso_kg": 0,
        "agua_l": 0, "observaciones": "Consumo de prueba",
    }, db_temporal)

    saldos = database.calcular_saldo_almacen(
        database.listar_recepciones(db_path=db_temporal),
        database.listar_consumos(db_path=db_temporal),
    )
    assert saldos["Carbonato de calcio"] == 480
    assert saldos["Melaza"] == 90


def test_reiniciar_datos_operativos_no_borra_usuarios(db_temporal):
    database.sembrar_operadores_y_usuarios(db_temporal)
    database.guardar_consumo({
        "mes": "2026-12", "fecha": "2026-12-25", "tipo_nucleo": "Núcleo 3",
        "carbonato_calcio_kg": 100, "dolomita_kg": 0, "melaza_kg": 10,
        "lignosulfonato_kg": 5, "oxido_magnesio_kg": 2, "yeso_kg": 3,
        "agua_l": 20, "observaciones": "Dato operativo",
    }, db_temporal)

    database.reiniciar_datos_produccion(db_temporal)

    assert database.listar_consumos(db_path=db_temporal) == []
    assert database.autenticar_usuario("admin", "admin123", db_temporal)["rol"] == "admin"
    operadores = database.listar_operadores(db_path=db_temporal)
    assert [item["nombre_completo"] for item in operadores] == ["Edwar Beltrán", "Luis Felipe"]


def test_guardar_filas_editadas_actualiza_y_elimina(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_consumo({
        "mes": "2026-12", "fecha": "2026-12-25", "tipo_nucleo": "Núcleo 3",
        "carbonato_calcio_kg": 100, "dolomita_kg": 0, "melaza_kg": 10,
        "lignosulfonato_kg": 5, "oxido_magnesio_kg": 2, "yeso_kg": 3,
        "agua_l": 20, "observaciones": "Antes",
    }, db_temporal)
    original = database.listar_consumos(db_path=db_temporal)
    editado = [dict(original[0])]
    editado[0]["observaciones"] = "Editado"

    database.guardar_filas_editadas(
        "consumo_materias_primas",
        original,
        editado,
        ["observaciones"],
        db_temporal,
    )
    assert database.listar_consumos(db_path=db_temporal)[0]["observaciones"] == "Editado"

    eliminados = database.guardar_filas_editadas(
        "consumo_materias_primas",
        database.listar_consumos(db_path=db_temporal),
        [],
        ["observaciones"],
        db_temporal,
    )
    assert eliminados
    assert database.listar_consumos(db_path=db_temporal) == []


def test_inventario_normaliza_materias_primas():
    recepciones = [
        {"materia_prima": "  ÓXIDO DE MAGNESIO ", "cantidad_recibida": 100},
        {"materia_prima": "carbonato de calcio", "cantidad_recibida": 500},
    ]
    consumos = [
        {
            "oxido_magnesio_kg": 25,
            "carbonato_calcio_kg": 100,
        }
    ]

    saldos = database.calcular_saldo_almacen(recepciones, consumos)

    assert saldos["Óxido de magnesio"] == 75
    assert saldos["Carbonato de calcio"] == 400


def test_recepcion_actualiza_cantidad_recibida(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_solicitud_multiples(
        "LOTE-UNICO",
        "Núcleo 3",
        "2026-12-25",
        "Operador",
        {"Óxido de magnesio": 80},
        db_temporal,
    )

    database.recibir_solicitud(
        "LOTE-UNICO",
        {"  OXIDO DE MAGNESIO  ": 75},
        "2026-12-26",
        "Almacén",
        "Granulación",
        db_temporal,
    )

    registros = database.listar_recepciones(db_path=db_temporal)
    recibida = next(
        fila for fila in registros
        if fila["num_formato"] == "LOTE-UNICO"
    )
    assert recibida["cantidad_recibida"] == 75
    assert recibida["estado"] == "Recibido"


def test_sincronizar_historial_consumos_inserta_edita_elimina(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_consumo({
        "mes": "2026-12",
        "fecha": "2026-12-20",
        "tipo_nucleo": "Núcleo 3",
        "carbonato_calcio_kg": 100,
        "dolomita_kg": 0,
        "melaza_kg": 20,
        "lignosulfonato_kg": 5,
        "oxido_magnesio_kg": 2,
        "yeso_kg": 3,
        "agua_l": 10,
        "observaciones": "Original",
    }, db_temporal)

    original = database.listar_consumos(db_path=db_temporal)
    editado = [dict(original[0])]
    editado[0]["observaciones"] = "Editado"
    editado.append({
        "id": None,
        "fecha": "2026-12-21",
        "tipo_nucleo": "Núcleo 5",
        "carbonato_calcio_kg": 0,
        "dolomita_kg": 200,
        "melaza_kg": 30,
        "lignosulfonato_kg": 4,
        "oxido_magnesio_kg": 2,
        "yeso_kg": 5,
        "agua_l": 15,
        "observaciones": "Nueva fila",
    })

    database.sincronizar_historial_consumos(original, editado, db_temporal)
    registros = database.listar_consumos(db_path=db_temporal)
    assert len(registros) == 2
    assert any(fila["observaciones"] == "Editado" for fila in registros)
    assert any(fila["observaciones"] == "Nueva fila" for fila in registros)

    database.sincronizar_historial_consumos(registros, [], db_temporal)
    assert database.listar_consumos(db_path=db_temporal) == []


def test_sincronizar_historial_molienda_recalcula_merma(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_molienda({
        "fecha":"2026-12-25","turno":"Mañana","numero_lote":"ML-100",
        "operador":"Edwar Beltrán","materia_prima":"Dolomita",
        "entrada_kg":1000,"molido_kg":920,"merma_kg":80,"rendimiento_pct":8,
        "hora_inicio":"06:00","hora_fin":"14:00","observaciones":"Original",
        "big_bags":10,"mineral_bruto":"Dolomita","densidad_aparente":1.2,
        "malla_control":"100",
    }, db_temporal)
    original = database.listar_molienda(db_temporal)
    editado = [dict(original[0])]
    editado[0]["kg_bruto"] = 800
    editado[0]["kg_fino"] = 760
    editado[0]["merma_kg"] = 0
    editado[0]["merma_pct"] = 0
    editado[0]["numero_lote"] = "ML-101"

    database.sincronizar_historial_molienda(original, editado, db_temporal)
    registro = database.listar_molienda(db_temporal)[0]
    assert registro["entrada_kg"] == 800
    assert registro["molido_kg"] == 760
    assert registro["merma_kg"] == 40
    assert registro["rendimiento_pct"] == pytest.approx(5)


def test_sincronizar_historial_granulacion_recalcula_totales(db_temporal):
    database.crear_tablas(db_temporal)
    database.guardar_produccion({
        "num_formato":"PG-100","fecha":"2026-12-25","turno":"Mañana",
        "tipo_nucleo":"Núcleo 3","operador":"Edwar Beltrán",
        "hora_inicio":"06:00","hora_fin":"14:00","temp_quemador_c":680,
        "producto_estandar_kg":750,"fino_kg":85,"grueso_kg":65,
        "total_salida_kg":900,"observaciones":"Original",
        "firma_operador":"","firma_supervisor":"",
    }, db_temporal)
    original = database.listar_produccion(db_temporal)
    editado = [dict(original[0])]
    editado[0]["numero_lote"] = "PG-101"
    editado[0]["producto_estandar_kg"] = 800
    editado[0]["fino_kg"] = 100
    editado[0]["grueso_kg"] = 100

    database.sincronizar_historial_granulacion(original, editado, db_temporal)
    registro = database.listar_produccion(db_temporal)[0]
    assert registro["total_salida_kg"] == 1000
    assert registro["num_formato"] == "PG-101"
