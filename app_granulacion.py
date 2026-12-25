import datetime

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import database


st.set_page_config(
    page_title="Control de Granulación",
    page_icon="🏭",
    layout="wide",
)

database.crear_tablas()
database.sembrar_datos_demo()


st.markdown(
    """
    <style>
    .stApp, [data-testid="stAppViewContainer"],
    [data-testid="stMain"], [data-testid="stMainBlockContainer"] {
        background-color: #F8FAFC;
        color: #0F172A;
    }
    [data-testid="stHeader"] { background-color: #1B4332; }
    h1, h2, h3, h4, h5, h6, p, span, div, label,
    [data-testid="stMarkdownContainer"],
    [data-testid="stMetricLabel"],
    [data-testid="stMetricValue"],
    [data-testid="stMetricDelta"] { color: #0F172A !important; }
    [data-testid="stMetric"] {
        background-color: #FFFFFF; border: 1px solid #CBD5E1;
        border-radius: 0.5rem; padding: 1rem; color: #0F172A;
    }
    .stTabs [data-baseweb="tab"] {
        color: #0F172A; background-color: #FFFFFF;
    }
    .stTabs [aria-selected="true"], .stTabs [aria-selected="true"] * {
        color: #FFFFFF !important; background-color: #1B4332;
    }
    .stButton button, .stDownloadButton button {
        background-color: #1B4332; color: #FFFFFF !important;
        border: 1px solid #1B4332;
    }
    .stButton button *, .stDownloadButton button * { color: #FFFFFF !important; }
    button[kind="secondary"]:has(div[data-testid="stMarkdownContainer"]) {}
    div[data-testid="stAlert"] p, div[data-testid="stAlert"] span,
    div[data-testid="stAlert"] div { color: #0F172A !important; }
    input, textarea, [data-baseweb="input"] input,
    [data-baseweb="textarea"] textarea, [data-baseweb="select"] span {
        color: #0F172A !important; background-color: #FFFFFF !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Intercepta Enter únicamente dentro de casillas; mueve el foco como Tab.
# El guardado depende exclusivamente de los botones visibles con icono de disco.
components.html(
    """
    <script>
    (function () {
      function interceptar() {
        const root = window.parent.document;
        const casillas = Array.from(root.querySelectorAll(
          'input[type="text"], input[type="number"]'
        ));
        casillas.forEach(function (casilla) {
          if (casilla.dataset.enterTabConfigurado === 'si') return;
          casilla.dataset.enterTabConfigurado = 'si';
          casilla.addEventListener('keydown', function (evento) {
            if (evento.key === 'Enter') {
              evento.preventDefault();
              evento.stopPropagation();
              const visibles = Array.from(root.querySelectorAll(
                'input[type="text"], input[type="number"]'
              )).filter(function (item) {
                return item.offsetParent !== null;
              });
              const indice = visibles.indexOf(casilla);
              if (indice >= 0 && visibles[indice + 1]) {
                visibles[indice + 1].focus();
              }
            }
          });
        });
      }
      interceptar();
      setInterval(interceptar, 500);
    })();
    </script>
    """,
    height=0,
)


def descargar_csv(df, nombre_archivo, etiqueta):
    csv_texto = df.to_csv(index=False, sep=";", encoding="utf-8-sig")
    st.download_button(
        f"📥 Descargar CSV filtrado ({len(df)} registros)",
        data=csv_texto,
        file_name=nombre_archivo,
        mime="text/csv",
        key=etiqueta,
    )


def seccion_eliminar(tabla, registros, clave_prefijo):
    st.subheader("🗑️ Eliminar registro")
    if not registros:
        st.info("No hay registros disponibles para eliminar.")
        return
    ids = [int(r["id"]) for r in registros]
    id_seleccionado = st.selectbox("ID del registro", ids, key=f"{clave_prefijo}_id")
    confirmado = st.checkbox(
        "⚠️ Confirmo que estoy seguro de eliminar permanentemente este registro",
        key=f"{clave_prefijo}_confirmar",
    )
    eliminar = st.button(
        "Eliminar definitivamente",
        disabled=not confirmado,
        key=f"{clave_prefijo}_eliminar",
        use_container_width=True,
        type="secondary",
    )
    st.markdown(
        f"""
        <style>
        .st-key-{clave_prefijo}_eliminar button {{
            background-color: #B91C1C !important;
            color: #FFFFFF !important;
            border: 1px solid #7F1D1D;
        }}
        .st-key-{clave_prefijo}_eliminar button * {{
            color: #FFFFFF !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    if eliminar:
        database.eliminar_por_id(tabla, id_seleccionado)
        st.success(f"Registro ID {id_seleccionado} eliminado.")
        st.rerun()


st.title("🏭 Control Operativo de Granulación")
st.caption("Digitalización de formatos operativos - área de fertilizantes minerales")

pestañas = st.tabs([
    "📥 Recepción Almacén → Granulación",
    "🧪 Consumo Núcleo 3",
    "🧪 Consumo Núcleo 5",
    "⚙️ Producción del Turno – Granulación",
])

# Pestaña 1: Recepción
with pestañas[0]:
    st.subheader("📥 Recepción Almacén → Granulación")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        num_lote_recepcion = st.text_input("N° de lote")
        fecha = st.date_input("Fecha", datetime.date.today())
        turno = st.selectbox("Turno", ["Mañana", "Tarde", "Noche"])
    with c2:
        tipo_nucleo = st.selectbox("Tipo de núcleo", ["Núcleo 3", "Núcleo 5"])
        materia_prima = st.text_input("Materia prima")
        unidad = st.selectbox("Unidad", ["kg", "L", "bultos"])
    with c3:
        cantidad_solicitada = st.number_input("Cantidad solicitada", min_value=0.0, step=1.0)
        cantidad_recibida = st.number_input("Cantidad recibida", min_value=0.0, step=1.0)
        lote_remision = st.text_input("Lote / remisión")
    with c4:
        entrega_almacen = st.text_input("Entrega Almacén")
        recibe_granulacion = st.text_input("Recibe Granulación")
        observaciones = st.text_area("Observaciones")

    if cantidad_recibida < cantidad_solicitada:
        st.warning("⚠️ Atención: la cantidad recibida es menor que la solicitada.")

    guardar = st.button("💾 Guardar recepción", use_container_width=True, key="guardar_recepcion")
    if guardar:
        database.guardar_recepcion({
            "num_formato": num_lote_recepcion,
            "mes": fecha.strftime("%Y-%m"),
            "fecha": fecha.isoformat(),
            "turno": turno,
            "tipo_nucleo": tipo_nucleo,
            "materia_prima": materia_prima,
            "unidad": unidad,
            "cantidad_solicitada": cantidad_solicitada,
            "cantidad_recibida": cantidad_recibida,
            "lote_remision": lote_remision,
            "entrega_almacen": entrega_almacen,
            "recibe_granulacion": recibe_granulacion,
            "observaciones": observaciones,
        })
        st.success("Recepción guardada correctamente.")
        st.rerun()

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        filtro_mes = st.text_input("Filtrar mes (AAAA-MM)", key="recepcion_mes")
    with c2:
        filtro_nucleo = st.selectbox("Filtrar núcleo", ["Todos", "Núcleo 3", "Núcleo 5"], key="recepcion_nucleo")

    recepciones = database.listar_recepciones(mes=filtro_mes or None, tipo_nucleo=filtro_nucleo)
    if recepciones:
        df_recepcion = pd.DataFrame(recepciones).rename(columns={"num_formato": "N° de lote"})
        st.dataframe(df_recepcion, use_container_width=True, hide_index=True)
        total_mes = sum(float(r["cantidad_recibida"]) for r in recepciones)
        st.metric("Total recibido", f"{total_mes:,.2f} (según unidad registrada)")
        descargar_csv(df_recepcion, "recepcion_almacen.csv", "csv_recepcion")
    else:
        st.info("No hay recepciones que coincidan con los filtros.")

    seccion_eliminar("recepciones_almacen", recepciones, "eliminar_recepcion")

# Pestaña 2: Consumo Núcleo 3
with pestañas[1]:
    st.subheader("🧪 Consumo Núcleo 3")
    c1, c2, c3 = st.columns(3)
    with c1:
        fecha_n3 = st.date_input("Fecha", datetime.date.today(), key="fecha_n3")
        carbonato = st.number_input("Carbonato de calcio (kg)", 0.0, step=1.0)
        melaza_n3 = st.number_input("Melaza (kg)", 0.0, step=1.0)
    with c2:
        ligno_n3 = st.number_input("Lignosulfonato (kg)", 0.0, step=1.0)
        oxido_n3 = st.number_input("Óxido de magnesio (kg)", 0.0, step=1.0)
        yeso_n3 = st.number_input("Yeso (kg)", 0.0, step=1.0)
    with c3:
        agua_n3 = st.number_input("Agua (L)", 0.0, step=1.0)
        observ_n3 = st.text_area("Observaciones", key="obs_n3")

    total_n3 = database.calcular_total_mezclado_nucleo_3(
        carbonato, melaza_n3, ligno_n3, oxido_n3, yeso_n3, agua_n3
    )
    st.metric("Total mezclado", f"{total_n3:,.2f}")
    guardar_n3 = st.button("💾 Guardar consumo Núcleo 3", use_container_width=True)
    if guardar_n3:
        database.guardar_consumo({
            "mes": fecha_n3.strftime("%Y-%m"), "fecha": fecha_n3.isoformat(),
            "tipo_nucleo": "Núcleo 3", "carbonato_calcio_kg": carbonato,
            "dolomita_kg": 0, "melaza_kg": melaza_n3,
            "lignosulfonato_kg": ligno_n3, "oxido_magnesio_kg": oxido_n3,
            "yeso_kg": yeso_n3, "agua_l": agua_n3, "observaciones": observ_n3,
        })
        st.success("Consumo de Núcleo 3 guardado.")
        st.rerun()

    mes_n3 = st.text_input("Mes de resumen (AAAA-MM)", key="mes_n3")
    consumos_n3 = database.listar_consumos(tipo_nucleo="Núcleo 3", mes=mes_n3 or None)
    if consumos_n3:
        df_n3 = pd.DataFrame(consumos_n3)
        resumen_n3 = pd.DataFrame([{
            "Carbonato de calcio kg": df_n3["carbonato_calcio_kg"].sum(),
            "Melaza kg": df_n3["melaza_kg"].sum(),
            "Lignosulfonato kg": df_n3["lignosulfonato_kg"].sum(),
            "Óxido de magnesio kg": df_n3["oxido_magnesio_kg"].sum(),
            "Yeso kg": df_n3["yeso_kg"].sum(), "Agua L": df_n3["agua_l"].sum(),
        }]).T.reset_index()
        resumen_n3.columns = ["Materia prima", "Total mensual"]
        st.dataframe(resumen_n3, use_container_width=True, hide_index=True)
        st.dataframe(df_n3, use_container_width=True, hide_index=True)
        descargar_csv(df_n3, "consumo_nucleo_3.csv", "csv_consumo_n3")
    else:
        st.info("No hay consumos de Núcleo 3 para el filtro seleccionado.")
    seccion_eliminar("consumo_materias_primas", consumos_n3, "eliminar_n3")

# Pestaña 3: Consumo Núcleo 5
with pestañas[2]:
    st.subheader("🧪 Consumo Núcleo 5")
    c1, c2, c3 = st.columns(3)
    with c1:
        fecha_n5 = st.date_input("Fecha", datetime.date.today(), key="fecha_n5")
        dolomita_n5 = st.number_input("Dolomita (kg)", 0.0, step=1.0)
        melaza_n5 = st.number_input("Melaza (kg)", 0.0, step=1.0)
    with c2:
        ligno_n5 = st.number_input("Lignosulfonato (kg)", 0.0, step=1.0)
        oxido_n5 = st.number_input("Óxido de magnesio (kg)", 0.0, step=1.0)
        yeso_n5 = st.number_input("Yeso (kg)", 0.0, step=1.0)
    with c3:
        agua_n5 = st.number_input("Agua (L)", 0.0, step=1.0)
        observ_n5 = st.text_area("Observaciones", key="obs_n5")

    total_n5 = database.calcular_total_mezclado_nucleo_5(
        dolomita_n5, melaza_n5, ligno_n5, oxido_n5, yeso_n5, agua_n5
    )
    st.metric("Total mezclado", f"{total_n5:,.2f}")
    guardar_n5 = st.button("💾 Guardar consumo Núcleo 5", use_container_width=True)
    if guardar_n5:
        database.guardar_consumo({
            "mes": fecha_n5.strftime("%Y-%m"), "fecha": fecha_n5.isoformat(),
            "tipo_nucleo": "Núcleo 5", "carbonato_calcio_kg": 0,
            "dolomita_kg": dolomita_n5, "melaza_kg": melaza_n5,
            "lignosulfonato_kg": ligno_n5, "oxido_magnesio_kg": oxido_n5,
            "yeso_kg": yeso_n5, "agua_l": agua_n5, "observaciones": observ_n5,
        })
        st.success("Consumo de Núcleo 5 guardado.")
        st.rerun()

    mes_n5 = st.text_input("Mes de resumen (AAAA-MM)", key="mes_n5")
    consumos_n5 = database.listar_consumos(tipo_nucleo="Núcleo 5", mes=mes_n5 or None)
    if consumos_n5:
        df_n5 = pd.DataFrame(consumos_n5)
        resumen_n5 = pd.DataFrame([{
            "Dolomita kg": df_n5["dolomita_kg"].sum(),
            "Melaza kg": df_n5["melaza_kg"].sum(),
            "Lignosulfonato kg": df_n5["lignosulfonato_kg"].sum(),
            "Óxido de magnesio kg": df_n5["oxido_magnesio_kg"].sum(),
            "Yeso kg": df_n5["yeso_kg"].sum(), "Agua L": df_n5["agua_l"].sum(),
        }]).T.reset_index()
        resumen_n5.columns = ["Materia prima", "Total mensual"]
        st.dataframe(resumen_n5, use_container_width=True, hide_index=True)
        st.dataframe(df_n5, use_container_width=True, hide_index=True)
        descargar_csv(df_n5, "consumo_nucleo_5.csv", "csv_consumo_n5")
    else:
        st.info("No hay consumos de Núcleo 5 para el filtro seleccionado.")
    seccion_eliminar("consumo_materias_primas", consumos_n5, "eliminar_n5")

# Pestaña 4: Producción
with pestañas[3]:
    st.subheader("⚙️ Producción del Turno – Granulación")
    c1, c2, c3 = st.columns(3)
    with c1:
        fecha_prod = st.date_input("Fecha", datetime.date.today())
        turno_prod = st.selectbox("Turno", ["Mañana", "Tarde", "Noche"], key="turno_prod")
        nucleo_prod = st.selectbox("Tipo de núcleo", ["Núcleo 3", "Núcleo 5"], key="nucleo_prod")
        num_lote_prod = st.text_input("N° de lote", key="lote_prod")
    with c2:
        operador = st.text_input("Operador")
        hora_inicio = st.time_input("Hora inicio", datetime.time(6, 0))
        hora_fin = st.time_input("Hora fin", datetime.time(14, 0))
        temp_quemador = st.number_input("Temperatura quemador (°C)", 0.0, step=1.0)
    with c3:
        estandar = st.number_input("Producto Estándar (kg)", 0.0, step=1.0)
        fino = st.number_input("Fino (kg)", 0.0, step=1.0)
        grueso = st.number_input("Grueso (kg)", 0.0, step=1.0)
        observ_prod = st.text_area("Observaciones")

    total_salida = database.calcular_total_salida(estandar, fino, grueso)
    rendimiento = (estandar / total_salida * 100) if total_salida else 0.0
    m1, m2 = st.columns(2)
    m1.metric("Total salida (kg)", f"{total_salida:,.2f}")
    m2.metric("% Rendimiento Estándar", f"{rendimiento:,.2f} %")

    c4, c5 = st.columns(2)
    with c4:
        firma_operador = st.text_input("Firma operador (nombre/código)")
    with c5:
        firma_supervisor = st.text_input("Firma supervisor (nombre/código)")

    guardar_prod = st.button("💾 Guardar producción", use_container_width=True, key="guardar_produccion")
    if guardar_prod:
        database.guardar_produccion({
            "num_formato": num_lote_prod, "fecha": fecha_prod.isoformat(),
            "turno": turno_prod, "tipo_nucleo": nucleo_prod, "operador": operador,
            "hora_inicio": hora_inicio.strftime("%H:%M"), "hora_fin": hora_fin.strftime("%H:%M"),
            "temp_quemador_c": temp_quemador, "producto_estandar_kg": estandar,
            "fino_kg": fino, "grueso_kg": grueso, "total_salida_kg": total_salida,
            "observaciones": observ_prod, "firma_operador": firma_operador,
            "firma_supervisor": firma_supervisor,
        })
        st.success("Producción del turno guardada.")
        st.rerun()

    st.divider()
    f1, f2, f3 = st.columns(3)
    with f1:
        filtro_mes_prod = st.text_input("Filtrar mes (AAAA-MM)", key="produccion_mes")
    with f2:
        filtro_turno_prod = st.selectbox("Filtrar turno", ["Todos", "Mañana", "Tarde", "Noche"], key="produccion_turno")
    with f3:
        filtro_nucleo_prod = st.selectbox("Filtrar núcleo", ["Todos", "Núcleo 3", "Núcleo 5"], key="produccion_nucleo")

    todas_producciones = database.listar_produccion()
    producciones = database.filtrar_registros(
        todas_producciones,
        {"mes": filtro_mes_prod or None, "turno": None if filtro_turno_prod == "Todos" else filtro_turno_prod,
         "tipo_nucleo": None if filtro_nucleo_prod == "Todos" else filtro_nucleo_prod},
    )
    if producciones:
        df_prod = pd.DataFrame(producciones).rename(columns={"num_formato": "N° de lote"})
        t1, t2, t3 = st.columns(3)
        t1.metric("Total estándar", f"{df_prod['producto_estandar_kg'].sum():,.2f} kg")
        t2.metric("Total fino", f"{df_prod['fino_kg'].sum():,.2f} kg")
        t3.metric("Total salida", f"{df_prod['total_salida_kg'].sum():,.2f} kg")
        st.dataframe(df_prod, use_container_width=True, hide_index=True)
        descargar_csv(df_prod, "produccion_turno.csv", "csv_produccion")
    else:
        st.info("No hay registros de producción que coincidan.")
    seccion_eliminar("produccion_turno", producciones, "eliminar_produccion")
