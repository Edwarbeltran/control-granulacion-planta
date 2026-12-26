import datetime
from io import BytesIO

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from fpdf import FPDF
from openpyxl import Workbook
import plotly.express as px

import database


st.set_page_config(page_title="Control de Granulación", page_icon="🏭", layout="wide")
database.crear_tablas()
database.sembrar_datos_demo()
database.sembrar_operadores_y_usuarios()


st.markdown("""
<style>
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"],[data-testid="stMainBlockContainer"]{background:#F8FAFC;color:#0F172A}
[data-testid="stHeader"]{background:#1B4332}
h1,h2,h3,h4,h5,h6,p,span,div,label,[data-testid="stMetricLabel"],[data-testid="stMetricValue"]{color:#0F172A!important}
[data-testid="stMetric"]{background:#FFFFFF;border:1px solid #CBD5E1;border-radius:.5rem;padding:1rem}
.stTabs [data-baseweb="tab"]{color:#0F172A;background:#FFFFFF}
.stTabs [aria-selected="true"],.stTabs [aria-selected="true"] *{color:#FFFFFF!important;background:#1B4332}
.stButton button,.stDownloadButton button{background:#1B4332!important;color:#FFFFFF!important;border:1px solid #1B4332}
.stButton button *,.stDownloadButton button *{color:#FFFFFF!important}
input,textarea,[data-baseweb="input"] input,[data-baseweb="textarea"] textarea,[data-baseweb="select"] span{color:#0F172A!important;background:#FFFFFF!important}
</style>
""", unsafe_allow_html=True)

components.html("""
<script>
(function(){
 const aplicar=()=>{const r=window.parent.document;const i=[...r.querySelectorAll('input[type="text"],input[type="number"]')];
 i.forEach(x=>{if(x.dataset.enterTab)return;x.dataset.enterTab='1';x.addEventListener('keydown',e=>{
 if(e.key==='Enter'){e.preventDefault();e.stopPropagation();const v=i.filter(y=>y.offsetParent!==null);const n=v.indexOf(x);if(n>=0&&v[n+1])v[n+1].focus();}
 })})};aplicar();setInterval(aplicar,500);
})();
</script>
""", height=0)


if "modo_edicion" not in st.session_state:
    st.session_state.modo_edicion = False

with st.sidebar:
    st.header("Permisos de Sesión")
    modo = st.radio(
        "Modo de acceso",
        ["👁️ Compartir / Solo Lectura (No editable)", "🔐 Modo Edición (Requiere Usuario y Contraseña)"],
    )
    puede_editar = False
    if modo.startswith("🔐"):
        usuario = st.text_input("Usuario")
        contrasena = st.text_input("Contraseña", type="password")
        if st.button("Validar acceso"):
            autenticado = database.autenticar_usuario(usuario, contrasena)
            if autenticado:
                st.session_state.modo_edicion = True
                st.success(f"Acceso habilitado: {autenticado['rol']}")
            else:
                st.session_state.modo_edicion = False
                st.error("Usuario o contraseña incorrectos")
        puede_editar = st.session_state.modo_edicion
    else:
        st.session_state.modo_edicion = False
        st.info("Modo solo lectura: los formularios y eliminaciones están bloqueados.")

    if puede_editar:
        with st.expander("⚙️ Administración de Base de Datos"):
            confirmar_reinicio = st.checkbox(
                "⚠️ Confirmo que quiero eliminar permanentemente todos los datos operativos",
                key="confirmar_reinicio_operativo",
            )
            if st.button(
                "🧹 Dejar Inventario y Registros en Cero (0.00)",
                disabled=not confirmar_reinicio,
                use_container_width=True,
            ):
                database.reiniciar_datos_produccion()
                st.success("Datos operativos reiniciados. Inventario en 0.00.")
                st.rerun()


def rango_fechas(clave):
    hoy = datetime.date.today()
    seleccion = st.date_input(
        "Rango de fechas",
        value=(hoy - datetime.timedelta(days=30), hoy),
        key=clave,
    )
    if isinstance(seleccion, tuple) and len(seleccion) == 2:
        return seleccion
    return seleccion, seleccion


def filtrar_fechas(datos, inicio, fin):
    resultado = []
    for fila in datos:
        valor = str(fila.get("fecha") or fila.get("fecha_solicitud") or "")[:10]
        try:
            fecha = datetime.date.fromisoformat(valor)
            if inicio <= fecha <= fin:
                resultado.append(fila)
        except ValueError:
            continue
    return resultado


def excel_bytes(df, nombre_hoja="Datos"):
    salida = BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.title = nombre_hoja[:31]
    for columna, encabezado in enumerate(df.columns, start=1):
        ws.cell(row=1, column=columna, value=str(encabezado))
    for fila_idx, fila in enumerate(df.itertuples(index=False, name=None), start=2):
        for columna, valor in enumerate(fila, start=1):
            ws.cell(row=fila_idx, column=columna, value=valor)
    wb.save(salida)
    return salida.getvalue()


def limpiar_texto_pdf(texto):
    """Normaliza texto para evitar UnicodeEncodeError en reportes PDF FPDF."""
    limpio = str(texto).replace("–", "-").replace("—", "-")
    return limpio.encode("latin-1", "ignore").decode("latin-1")


def pdf_bytes(df, titulo):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.multi_cell(0, 8, limpiar_texto_pdf(titulo))
    pdf.set_font("Helvetica", "", 8)
    columnas = list(df.columns)
    ancho = 190 / max(len(columnas), 1)
    for encabezado in columnas:
        pdf.cell(ancho, 7, limpiar_texto_pdf(str(encabezado))[:18], border=1)
    pdf.ln()
    for fila in df.head(80).itertuples(index=False, name=None):
        for valor in fila:
            pdf.cell(ancho, 6, limpiar_texto_pdf(str(valor))[:18], border=1)
        pdf.ln()
    return bytes(pdf.output())


def tabla_interactiva_historica(tabla, df, clave, puede_editar):
    """Muestra un editor Excel en modo edición y una tabla normal en solo lectura."""
    if puede_editar:
        registros_originales = df.to_dict("records")
        editado = st.data_editor(
            df,
            num_rows="dynamic",
            hide_index=True,
            use_container_width=True,
            disabled=["id"],
            key=f"{clave}_editor",
        )
        ids_originales = {int(r["id"]) for r in registros_originales if r.get("id") is not None}
        ids_editados = {
            int(r["id"]) for r in editado.to_dict("records")
            if r.get("id") is not None
        }
        eliminados = sorted(ids_originales - ids_editados)
        confirmacion_eliminacion = True
        if eliminados:
            confirmacion_eliminacion = st.checkbox(
                "⚠️ Confirmo la eliminación permanente de las filas seleccionadas",
                key=f"{clave}_confirmar_editor",
            )
        if st.button(
            "💾 Guardar cambios editados en la tabla",
            key=f"{clave}_guardar_editor",
            use_container_width=True,
            disabled=not confirmacion_eliminacion,
        ):
            columnas = [columna for columna in df.columns if columna != "id"]
            database.guardar_filas_editadas(
                tabla,
                registros_originales,
                editado.to_dict("records"),
                columnas,
            )
            st.success("Cambios guardados y/o filas eliminadas.")
            st.rerun()
        return
    st.dataframe(df, use_container_width=True, hide_index=True)


def descargas_duales(df, prefijo, clave, titulo):
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            f"📄 PDF oficial ({len(df)} registros)",
            data=pdf_bytes(df, titulo),
            file_name=f"{prefijo}.pdf",
            mime="application/pdf",
            key=f"{clave}_pdf",
        )
    with c2:
        st.download_button(
            f"📊 Excel editable ({len(df)} registros)",
            data=excel_bytes(df),
            file_name=f"{prefijo}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{clave}_xlsx",
        )


def eliminar_confirmado(tabla, registros, clave):
    st.subheader("🗑️ Eliminar registro")
    if not registros:
        st.info("No hay registros disponibles.")
        return
    id_eliminar = st.selectbox("ID del registro", [int(r["id"]) for r in registros], key=f"{clave}_id")
    confirmado = st.checkbox("⚠️ Confirmo que estoy seguro de eliminar permanentemente este registro", key=f"{clave}_confirm")
    if st.button("Eliminar definitivamente", disabled=not confirmado, key=f"{clave}_boton", use_container_width=True):
        database.eliminar_por_id(tabla, id_eliminar)
        st.success(f"Registro ID {id_eliminar} eliminado.")
        st.rerun()


st.title("🏭 Control Operativo de Granulación")
pestañas = st.tabs([
    "🏭 Almacén de Granulación",
    "🧪 Consumo de Materias Primas",
    "⚙️ Producción del Turno – Granulación",
    "⚙️ Producción de Molienda",
    "🤖 Asistente IA y Gráficos",
])

# Pestaña Almacén
with pestañas[0]:
    st.subheader("🏭 Almacén de Granulación")
    recepciones_todas = database.listar_recepciones()
    consumos_todos = database.listar_consumos()
    saldos = database.calcular_saldo_almacen(recepciones_todas, consumos_todos)

    st.markdown("### A — 📦 Inventario Disponible Actual en Granulación")
    tarjeta_cols = st.columns(4)
    for indice, (nombre, _, unidad) in enumerate(database.MATERIAS_PRIMAS):
        with tarjeta_cols[indice % 4]:
            st.metric(nombre, f"{saldos[nombre]:,.2f} {unidad}")

    df_kardex = pd.DataFrame([
        {"Materia prima": nombre, "Saldo disponible": saldos[nombre], "Unidad": unidad}
        for nombre, _, unidad in database.MATERIAS_PRIMAS
    ])
    st.dataframe(df_kardex, use_container_width=True, hide_index=True)
    materias_con_deficit = [
        nombre for nombre, saldo in saldos.items()
        if saldo < 0
    ]
    if materias_con_deficit:
        st.warning(
            "Déficit de inventario: "
            + ", ".join(
                f"{nombre} ({saldos[nombre]:,.2f})"
                for nombre in materias_con_deficit
            )
        )

    st.markdown("### B — 📝 Sub-formato 1: Solicitud de Pedido a Almacén")
    tipo_solicitud = st.selectbox("Tipo de núcleo", ["Núcleo 3", "Núcleo 5", "Todas las materias primas"], key="tipo_solicitud")
    if tipo_solicitud == "Núcleo 3":
        materias_solicitud = ["Carbonato de calcio", "Melaza", "Lignosulfonato", "Óxido de magnesio", "Yeso", "Agua"]
    elif tipo_solicitud == "Núcleo 5":
        materias_solicitud = ["Dolomita", "Melaza", "Lignosulfonato", "Óxido de magnesio", "Yeso", "Agua"]
    else:
        materias_solicitud = [nombre for nombre, _, _ in database.MATERIAS_PRIMAS]

    c1, c2, c3 = st.columns(3)
    with c1:
        numero_lote = st.text_input("N° de lote", key="lote_solicitud")
        fecha_solicitud = st.date_input("Fecha de solicitud", datetime.date.today(), key="fecha_solicitud")
    with c2:
        solicitado_por = st.text_input("Solicitado por")
        observacion_solicitud = st.text_area("Observaciones", key="observacion_solicitud")
    with c3:
        st.caption("Complete la cantidad solicitada de cada materia.")

    solicitud_armada = {}
    df_solicitud = pd.DataFrame()
    encabezado_solicitud = st.columns([3, 2, 2])
    encabezado_solicitud[0].markdown("**Materia prima**")
    encabezado_solicitud[1].markdown("**Cantidad solicitada**")
    encabezado_solicitud[2].markdown("**Unidad**")
    for nombre in materias_solicitud:
        unidad = next((unidad for materia, _, unidad in database.MATERIAS_PRIMAS if materia == nombre), "kg")
        fila = st.columns([3, 2, 2])
        fila[0].write(f"{nombre} ({unidad})")
        solicitada = fila[1].number_input(f"Solicitada {nombre}", min_value=0.0, step=1.0, key=f"sol_{nombre}", label_visibility="collapsed")
        fila[2].write(unidad)
        if solicitada > 0:
            solicitud_armada[nombre] = solicitada

    if puede_editar:
        if st.button("💾 Guardar solicitud múltiple", use_container_width=True, key="guardar_solicitud_multiple"):
            if not solicitud_armada:
                st.warning("Digite al menos una materia prima.")
            else:
                database.guardar_solicitud_multiples(
                    numero_lote, tipo_solicitud, fecha_solicitud,
                    solicitado_por, solicitud_armada,
                )
                st.success(f"Solicitud múltiple guardada: {len(solicitud_armada)} materias primas.")
                st.rerun()

    if solicitud_armada:
        df_solicitud = pd.DataFrame([
            {"N° de lote / orden": numero_lote, "Fecha solicitud": fecha_solicitud.isoformat(),
             "Solicitado por": solicitado_por, "Materia prima": nombre,
             "Cantidad solicitada": cantidad, "Estado": "Solicitado"}
            for nombre, cantidad in solicitud_armada.items()
        ])
        st.markdown("**Solicitud recién armada**")
        st.dataframe(df_solicitud, use_container_width=True, hide_index=True)
        cex, cpdf = st.columns(2)
        with cex:
            st.download_button(
                "📊 Descargar Solicitud en Excel (.xlsx)",
                data=excel_bytes(df_solicitud),
                file_name="solicitud_materias_primas.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        with cpdf:
            st.download_button(
                "📄 PDF de solicitud",
                data=pdf_bytes(df_solicitud, "SOLICITUD DE MATERIAS PRIMAS – ALMACÉN DE GRANULACIÓN"),
                file_name="solicitud_materias_primas.pdf",
                mime="application/pdf",
            )

    st.markdown("### C — ✅ Sub-formato 2: Registro y Comparación de Recepción")
    recepciones_pendientes = [
        r for r in recepciones_todas
        if str(r.get("estado") or "Solicitado") == "Solicitado"
    ]
    if recepciones_pendientes:
        lotes_pendientes = sorted({str(r["num_formato"]) for r in recepciones_pendientes})
        lote_recepcion = st.selectbox("Solicitud pendiente", lotes_pendientes)
        filas_lote = [r for r in recepciones_pendientes if str(r["num_formato"]) == lote_recepcion]
        fecha_entrega = st.date_input("Fecha de entrega", datetime.date.today(), key="fecha_entrega_recepcion")
        entrega = st.text_input("Entrega Almacén", key="entrega_almacen_recepcion")
        recibe = st.text_input("Recibe Granulación", key="recibe_granulacion_recepcion")
        recibidos = {}
        comparativa = []
        for fila in filas_lote:
            nombre = fila["materia_prima"]
            real = st.number_input(
                f"Cantidad real recibida - {nombre}",
                min_value=0.0,
                step=1.0,
                key=f"recibir_{lote_recepcion}_{nombre}",
            )
            recibidos[nombre] = real
            solicitado = float(fila["cantidad_solicitada"])
            comparativa.append({
                "Materia prima": nombre,
                "Solicitado": solicitado,
                "Recibido": real,
                "Diferencia": real - solicitado,
            })
        st.dataframe(pd.DataFrame(comparativa), use_container_width=True, hide_index=True)
        if puede_editar and st.button("✅ Guardar recepción y actualizar inventario", use_container_width=True):
            database.recibir_solicitud(
                lote_recepcion, recibidos, fecha_entrega, entrega, recibe,
            )
            st.success("Recepción guardada e inventario actualizado.")
            st.rerun()
    else:
        st.info("No existen solicitudes pendientes.")

    st.divider()
    inicio, fin = rango_fechas("almacen_rango")
    recepciones_filtradas = filtrar_fechas(database.listar_recepciones(), inicio, fin)
    df_recepciones = pd.DataFrame(recepciones_filtradas).rename(columns={"num_formato": "N° de lote"}) if recepciones_filtradas else pd.DataFrame()
    if not df_recepciones.empty:
        tabla_interactiva_historica(
            "recepciones_almacen",
            df_recepciones,
            "historial_almacen",
            puede_editar,
        )
        descargas_duales(df_recepciones, "almacen_granulacion", "almacen", "ALMACÉN DE GRANULACIÓN")
    if puede_editar:
        eliminar_confirmado("recepciones_almacen", recepciones_filtradas, "eliminar_almacen")

# Pestaña consumo
with pestañas[1]:
    st.subheader("🧪 Consumo de Materias Primas")
    tipo_consumo = st.selectbox("Tipo de núcleo", ["Núcleo 3", "Núcleo 5"], key="consumo_tipo")
    fecha_consumo = st.date_input("Fecha", datetime.date.today(), key="consumo_fecha")
    cantidades = {}
    columnas = st.columns(3)
    composicion = database.COMPOSICION_NUCLEOS[tipo_consumo]
    for indice, (campo, etiqueta) in enumerate(composicion):
        with columnas[indice % 3]:
            cantidades[campo] = st.number_input(etiqueta, min_value=0.0, step=1.0, key=f"campo_{campo}")
    total_consumo = sum(cantidades.values())
    st.metric("Total acumulado", f"{total_consumo:,.2f}")
    observacion_consumo = st.text_area("Observaciones", key="observacion_consumo")
    if puede_editar and st.button("💾 Guardar consumo", use_container_width=True, key="guardar_consumo"):
        datos = {"mes":fecha_consumo.strftime("%Y-%m"),"fecha":fecha_consumo.isoformat(),"tipo_nucleo":tipo_consumo,
                 "carbonato_calcio_kg":cantidades.get("carbonato_calcio_kg",0),"dolomita_kg":cantidades.get("dolomita_kg",0),
                 "melaza_kg":cantidades.get("melaza_kg",0),"lignosulfonato_kg":cantidades.get("lignosulfonato_kg",0),
                 "oxido_magnesio_kg":cantidades.get("oxido_magnesio_kg",0),"yeso_kg":cantidades.get("yeso_kg",0),
                 "agua_l":cantidades.get("agua_l",0),"observaciones":observacion_consumo}
        database.guardar_consumo(datos)
        st.success("Consumo guardado.")
        st.rerun()

    st.divider()
    st.subheader("📋 Historial de Consumos por Fecha (Tabla Interactiva)")
    hf1, hf2 = st.columns(2)
    with hf1:
        inicio_historial, fin_historial = rango_fechas("historial_consumo_rango")
    with hf2:
        nucleo_historial = st.selectbox(
            "Filtrar por núcleo",
            ["Todos", "Núcleo 3", "Núcleo 5"],
            key="historial_consumo_nucleo",
        )

    filtro_nucleo = None if nucleo_historial == "Todos" else nucleo_historial
    consumos_historial = database.listar_consumos(tipo_nucleo=filtro_nucleo)
    consumos_historial = filtrar_fechas(consumos_historial, inicio_historial, fin_historial)

    if consumos_historial:
        df_historial = pd.DataFrame(consumos_historial)
    else:
        df_historial = pd.DataFrame(columns=[
            "id", "fecha", "tipo_nucleo", "carbonato_calcio_kg", "dolomita_kg",
            "melaza_kg", "lignosulfonato_kg", "oxido_magnesio_kg", "yeso_kg",
            "agua_l", "observaciones",
        ])

    columnas_historial = [
        "id", "fecha", "tipo_nucleo", "carbonato_calcio_kg", "dolomita_kg",
        "melaza_kg", "lignosulfonato_kg", "oxido_magnesio_kg", "yeso_kg",
        "agua_l", "observaciones",
    ]
    df_historial = df_historial.reindex(columns=columnas_historial)
    columnas_total = [
        "carbonato_calcio_kg", "dolomita_kg", "melaza_kg",
        "lignosulfonato_kg", "oxido_magnesio_kg", "yeso_kg", "agua_l",
    ]
    for columna in columnas_total:
        df_historial[columna] = pd.to_numeric(df_historial[columna], errors="coerce").fillna(0)
    df_historial["total_consumido"] = df_historial[columnas_total].sum(axis=1)

    if puede_editar:
        editor_columnas = [
            "id", "fecha", "tipo_nucleo", "carbonato_calcio_kg", "dolomita_kg",
            "melaza_kg", "lignosulfonato_kg", "oxido_magnesio_kg", "yeso_kg",
            "agua_l", "total_consumido", "observaciones",
        ]
        df_editor = df_historial.reindex(columns=editor_columnas)
        df_editado = st.data_editor(
            df_editor,
            num_rows="dynamic",
            hide_index=True,
            use_container_width=True,
            disabled=["id", "total_consumido"],
            column_config={
                "tipo_nucleo": st.column_config.SelectboxColumn(
                    "tipo_nucleo",
                    options=["Núcleo 3", "Núcleo 5"],
                ),
                "fecha": st.column_config.TextColumn("fecha"),
            },
            key="editor_historial_consumos",
        )

        ids_originales = {
            int(fila["id"]) for fila in df_historial.to_dict("records")
            if fila.get("id") is not None
        }
        ids_editados = {
            int(fila["id"]) for fila in df_editado.to_dict("records")
            if fila.get("id") is not None
            and pd.notna(fila.get("id"))
        }
        ids_borrados = ids_originales - ids_editados
        confirmado_borrado = True
        if ids_borrados:
            confirmado_borrado = st.checkbox(
                "⚠️ Confirmo la eliminación permanente de las filas seleccionadas",
                key="confirmar_borrado_consumos",
            )

        if st.button(
            "💾 Guardar cambios del historial en base de datos",
            use_container_width=True,
            disabled=not confirmado_borrado,
            key="guardar_historial_consumos",
        ):
            filas_edicion = df_editado.drop(
                columns=["total_consumido"], errors="ignore"
            ).to_dict("records")
            database.sincronizar_historial_consumos(
                df_historial.to_dict("records"),
                filas_edicion,
            )
            st.success("Historial de consumos actualizado.")
            st.rerun()
        df_exportacion = df_editado.copy()
    else:
        df_exportacion = df_historial[
            [
                "id", "fecha", "tipo_nucleo", "carbonato_calcio_kg", "dolomita_kg",
                "melaza_kg", "lignosulfonato_kg", "oxido_magnesio_kg", "yeso_kg",
                "agua_l", "total_consumido", "observaciones",
            ]
        ]
        st.dataframe(df_exportacion, use_container_width=True, hide_index=True)

    fila_totales = df_exportacion.copy()
    if not fila_totales.empty:
        total_dict = {"id": "TOTAL", "fecha": "", "tipo_nucleo": "", "observaciones": ""}
        for columna in columnas_total + ["total_consumido"]:
            if columna in fila_totales:
                total_dict[columna] = pd.to_numeric(
                    fila_totales[columna], errors="coerce"
                ).fillna(0).sum()
        fila_totales = pd.concat(
            [fila_totales, pd.DataFrame([total_dict])],
            ignore_index=True,
        )

    cd1, cd2 = st.columns(2)
    with cd1:
        st.download_button(
            "📊 Descargar Historial de Consumo en Excel (.xlsx)",
            data=excel_bytes(fila_totales),
            file_name="historial_consumo_materias_primas.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="descarga_historial_consumo_excel",
        )
    with cd2:
        st.download_button(
            "📄 Descargar Historial de Consumo en PDF (No editable)",
            data=pdf_bytes(fila_totales, "HISTORIAL DE CONSUMO DE MATERIAS PRIMAS"),
            file_name="historial_consumo_materias_primas.pdf",
            mime="application/pdf",
            key="descarga_historial_consumo_pdf",
        )

# Pestaña Granulación
with pestañas[2]:
    st.subheader("⚙️ Producción del Turno – Granulación")
    operadores_gran = database.listar_operadores("Granulación")
    opciones_operadores = [f"{o['codigo']} - {o['nombre_completo']}" for o in operadores_gran] or ["Operador sin registrar"]
    c1,c2,c3=st.columns(3)
    with c1:
        fecha_prod=st.date_input("Fecha",datetime.date.today(),key="fecha_prod")
        turno_prod=st.selectbox("Turno",["Mañana","Tarde","Noche"],key="turno_prod")
        nucleo_prod=st.selectbox("Tipo de núcleo",["Núcleo 3","Núcleo 5"],key="nucleo_prod")
        lote_prod=st.text_input("N° de lote",key="lote_prod")
    with c2:
        operador_prod=st.selectbox("Operador",opciones_operadores,key="operador_prod")
        hora_inicio=st.time_input("Hora Inicio Turno",datetime.time(6,0),key="hi_prod")
        hora_fin=st.time_input("Hora Fin Turno",datetime.time(14,0),key="hf_prod")
        temp=st.number_input("Temperatura quemador (°C)",0.0,step=1.0)
    with c3:
        estandar=st.number_input("Producto Estándar (kg)",0.0,step=1.0)
        fino=st.number_input("Fino (kg)",0.0,step=1.0)
        grueso=st.number_input("Grueso (kg)",0.0,step=1.0)
        observ_prod=st.text_area("Observaciones",key="observ_prod")
    total=database.calcular_total_salida(estandar,fino,grueso)
    pct=database.calcular_porcentajes_produccion(estandar,fino,grueso)
    mc1,mc2,mc3,mc4=st.columns(4)
    mc1.metric("Total salida (kg)",f"{total:,.2f}")
    mc2.metric("% Estándar",f"{pct['% Estándar']:,.2f}%")
    mc3.metric("% Fino",f"{pct['% Fino']:,.2f}%")
    mc4.metric("% Grueso",f"{pct['% Grueso']:,.2f}%")
    firma_operador=st.text_input("Firma operador (nombre/código)")
    firma_supervisor=st.text_input("Firma supervisor (nombre/código)")
    if puede_editar and st.button("💾 Guardar producción",use_container_width=True,key="guardar_prod"):
        database.guardar_produccion({"num_formato":lote_prod,"fecha":fecha_prod.isoformat(),"turno":turno_prod,
            "tipo_nucleo":nucleo_prod,"operador":operador_prod,"hora_inicio":hora_inicio.strftime("%H:%M"),
            "hora_fin":hora_fin.strftime("%H:%M"),"temp_quemador_c":temp,"producto_estandar_kg":estandar,
            "fino_kg":fino,"grueso_kg":grueso,"total_salida_kg":total,"observaciones":observ_prod,
            "firma_operador":firma_operador,"firma_supervisor":firma_supervisor})
        st.success("Producción guardada.")
        st.rerun()
    st.divider()
    st.subheader("📋 Historial de Producción de Granulación (Tabla Interactiva)")
    hf1, hf2, hf3 = st.columns(3)
    with hf1:
        inicio_prod, fin_prod = rango_fechas("historial_granulacion_rango")
    with hf2:
        turno_historial = st.selectbox(
            "Turno",
            ["Todos", "Mañana", "Tarde", "Noche"],
            key="historial_granulacion_turno",
        )
    with hf3:
        nucleo_historial = st.selectbox(
            "Tipo de núcleo",
            ["Todos", "Núcleo 3", "Núcleo 5"],
            key="historial_granulacion_nucleo",
        )

    producciones = filtrar_fechas(database.listar_produccion(), inicio_prod, fin_prod)
    if turno_historial != "Todos":
        producciones = [r for r in producciones if r.get("turno") == turno_historial]
    if nucleo_historial != "Todos":
        producciones = [r for r in producciones if r.get("tipo_nucleo") == nucleo_historial]

    columnas_gran = [
        "id", "fecha", "turno", "numero_lote", "operador", "tipo_nucleo",
        "temp_quemador_c", "producto_estandar_kg", "fino_kg", "grueso_kg",
        "total_salida_kg", "pct_estandar", "pct_fino", "pct_grueso",
        "hora_inicio", "hora_fin", "observaciones",
    ]
    if producciones:
        df_gran = pd.DataFrame(producciones)
    else:
        df_gran = pd.DataFrame(columns=columnas_gran)
    df_gran = df_gran.reindex(columns=[
        "id", "fecha", "turno", "num_formato", "operador", "tipo_nucleo",
        "temp_quemador_c", "producto_estandar_kg", "fino_kg", "grueso_kg",
        "total_salida_kg", "hora_inicio", "hora_fin", "observaciones",
    ]).rename(columns={"num_formato": "numero_lote"})
    for columna in ["temp_quemador_c", "producto_estandar_kg", "fino_kg", "grueso_kg", "total_salida_kg"]:
        df_gran[columna] = pd.to_numeric(df_gran[columna], errors="coerce").fillna(0)
    df_gran["pct_estandar"] = 0.0
    df_gran["pct_fino"] = 0.0
    df_gran["pct_grueso"] = 0.0
    for indice, fila in df_gran.iterrows():
        pct_fila = database.calcular_porcentajes_produccion(
            fila["producto_estandar_kg"], fila["fino_kg"], fila["grueso_kg"]
        )
        df_gran.loc[indice, "pct_estandar"] = pct_fila["% Estándar"]
        df_gran.loc[indice, "pct_fino"] = pct_fila["% Fino"]
        df_gran.loc[indice, "pct_grueso"] = pct_fila["% Grueso"]
    df_gran = df_gran.reindex(columns=columnas_gran)

    if puede_editar:
        df_gran_editado = st.data_editor(
            df_gran,
            num_rows="dynamic",
            hide_index=True,
            use_container_width=True,
            disabled=["id", "total_salida_kg", "pct_estandar", "pct_fino", "pct_grueso"],
            key="editor_historial_granulacion",
        )
        originales = df_gran.to_dict("records")
        ids_originales = {int(r["id"]) for r in originales if r.get("id") is not None}
        ids_presentes = {
            int(r["id"]) for r in df_gran_editado.to_dict("records")
            if r.get("id") is not None and pd.notna(r.get("id"))
        }
        eliminados = ids_originales - ids_presentes
        confirmado = not eliminados or st.checkbox(
            "⚠️ Confirmo la eliminación permanente de las filas seleccionadas",
            key="confirmar_granulacion_editor",
        )
        if st.button(
            "💾 Guardar cambios del historial de Granulación",
            use_container_width=True,
            disabled=not confirmado,
            key="guardar_historial_granulacion",
        ):
            filas = df_gran_editado.drop(
                columns=["total_salida_kg", "pct_estandar", "pct_fino", "pct_grueso"],
                errors="ignore",
            ).to_dict("records")
            database.sincronizar_historial_granulacion(originales, filas)
            st.success("Historial de Granulación actualizado.")
            st.rerun()
        df_gran_exportar = df_gran_editado
    else:
        df_gran_exportar = df_gran
        st.dataframe(df_gran_exportar, use_container_width=True, hide_index=True)

    export_gran = df_gran_exportar.copy()
    if not export_gran.empty:
        fila_total = {"id": "TOTAL", "fecha": "", "turno": "", "numero_lote": "",
                      "operador": "", "tipo_nucleo": "", "observaciones": ""}
        for columna in ["temp_quemador_c", "producto_estandar_kg", "fino_kg", "grueso_kg",
                        "total_salida_kg", "pct_estandar", "pct_fino", "pct_grueso"]:
            if columna in export_gran:
                fila_total[columna] = pd.to_numeric(export_gran[columna], errors="coerce").fillna(0).sum() if "pct_" not in columna else ""
        export_gran = pd.concat([export_gran, pd.DataFrame([fila_total])], ignore_index=True)
    cg1, cg2 = st.columns(2)
    with cg1:
        st.download_button(
            "📊 Descargar Historial Granulación en Excel (.xlsx)",
            data=excel_bytes(export_gran),
            file_name="historial_produccion_granulacion.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="historial_granulacion_excel",
        )
    with cg2:
        st.download_button(
            "📄 Descargar Historial Granulación en PDF (No editable)",
            data=pdf_bytes(export_gran, "HISTORIAL DE PRODUCCIÓN DE GRANULACIÓN"),
            file_name="historial_produccion_granulacion.pdf",
            mime="application/pdf",
            key="historial_granulacion_pdf",
        )

# Pestaña Molienda
with pestañas[3]:
    st.subheader("⚙️ Producción de Molienda")
    operadores_molienda=database.listar_operadores("Molienda")
    opciones=[f"{o['codigo']} - {o['nombre_completo']}" for o in operadores_molienda] or ["Operador sin registrar"]
    c1,c2,c3=st.columns(3)
    with c1:
        fecha_m=st.date_input("Fecha",datetime.date.today(),key="fecha_molienda")
        turno_m=st.selectbox("Turno",["Mañana","Tarde","Noche"],key="turno_molienda")
        lote_m=st.text_input("N° de lote",key="lote_molienda")
    with c2:
        operador_m=st.selectbox("Operador",opciones,key="operador_molienda")
        materia_m=st.selectbox("Materia prima",[n for n,_,_ in database.MATERIAS_PRIMAS],key="materia_molienda")
        kg_bruto_m=st.number_input("Kg Bruto",0.0,step=1.0,key="kg_bruto_molienda")
    with c3:
        kg_fino_m=st.number_input("Kg Fino",0.0,step=1.0,key="kg_fino_molienda")
        big_bags_m=st.number_input("Cantidad de Big Bags",0,step=1,key="big_bags_molienda")
        hora_i_m=st.time_input("Hora Inicio Turno",datetime.time(6,0),key="hi_molienda")
        hora_f_m=st.time_input("Hora Fin Turno",datetime.time(14,0),key="hf_molienda")
    observ_m=st.text_area("Observaciones",key="observ_molienda")
    merma_m,pct_merma_m=database.calcular_merma_molienda(kg_bruto_m,kg_fino_m)
    peso_promedio=database.calcular_peso_promedio_big_bag(kg_fino_m,big_bags_m)
    a,b,c=st.columns(3)
    a.metric("Merma (kg)",f"{merma_m:,.2f}")
    b.metric("% Merma",f"{pct_merma_m:,.2f}%")
    c.metric("Peso promedio / Big Bag (kg)",f"{peso_promedio:,.2f}")
    if puede_editar and st.button("💾 Guardar molienda",use_container_width=True,key="guardar_molienda"):
        database.guardar_molienda({"fecha":fecha_m.isoformat(),"turno":turno_m,"numero_lote":lote_m,
            "operador":operador_m,"materia_prima":materia_m,"entrada_kg":kg_bruto_m,"molido_kg":kg_fino_m,
            "merma_kg":merma_m,"rendimiento_pct":pct_merma_m,"hora_inicio":hora_i_m.strftime("%H:%M"),
            "hora_fin":hora_f_m.strftime("%H:%M"),"observaciones":observ_m,"big_bags":int(big_bags_m)})
        st.success("Producción de molienda guardada.")
        st.rerun()
    st.divider()
    st.subheader("📋 Historial de Producción de Molienda (Tabla Interactiva)")
    mh1, mh2 = st.columns(2)
    with mh1:
        inicio_mol, fin_mol = rango_fechas("historial_molienda_rango")
    with mh2:
        operador_historial = st.selectbox(
            "Operador",
            ["Todos", "Edwar Beltrán", "Luis Felipe"],
            key="historial_molienda_operador",
        )

    molienda = filtrar_fechas(database.listar_molienda(), inicio_mol, fin_mol)
    if operador_historial != "Todos":
        molienda = [r for r in molienda if operador_historial in str(r.get("operador") or "")]

    columnas_mol = [
        "id", "fecha", "turno", "numero_lote", "operador", "mineral_bruto",
        "kg_bruto", "kg_fino", "merma_kg", "merma_pct", "big_bags",
        "densidad_aparente", "malla_control", "hora_inicio", "hora_fin",
        "observaciones",
    ]
    df_mol = pd.DataFrame(molienda) if molienda else pd.DataFrame(columns=columnas_mol)
    df_mol = df_mol.reindex(columns=[
        "id", "fecha", "turno", "numero_lote", "operador", "mineral_bruto",
        "entrada_kg", "molido_kg", "merma_kg", "rendimiento_pct", "big_bags",
        "densidad_aparente", "malla_control", "hora_inicio", "hora_fin", "observaciones",
    ]).rename(columns={"entrada_kg":"kg_bruto","molido_kg":"kg_fino","rendimiento_pct":"merma_pct"})
    if "mineral_bruto" not in df_mol:
        df_mol["mineral_bruto"] = ""
    for columna in ["kg_bruto","kg_fino","merma_kg","merma_pct","big_bags","densidad_aparente"]:
        df_mol[columna] = pd.to_numeric(df_mol[columna], errors="coerce").fillna(0)
    for indice, fila in df_mol.iterrows():
        merma, pct_merma = database.calcular_merma_molienda(fila["kg_bruto"], fila["kg_fino"])
        df_mol.loc[indice, "merma_kg"] = merma
        df_mol.loc[indice, "merma_pct"] = pct_merma
    df_mol = df_mol.reindex(columns=columnas_mol)

    if puede_editar:
        df_mol_editado = st.data_editor(
            df_mol,
            num_rows="dynamic",
            hide_index=True,
            use_container_width=True,
            disabled=["id", "merma_kg", "merma_pct"],
            key="editor_historial_molienda",
        )
        originales_mol = df_mol.to_dict("records")
        ids_originales_mol = {int(r["id"]) for r in originales_mol if r.get("id") is not None}
        ids_presentes_mol = {
            int(r["id"]) for r in df_mol_editado.to_dict("records")
            if r.get("id") is not None and pd.notna(r.get("id"))
        }
        eliminados_mol = ids_originales_mol - ids_presentes_mol
        confirmado_mol = not eliminados_mol or st.checkbox(
            "⚠️ Confirmo la eliminación permanente de las filas seleccionadas",
            key="confirmar_molienda_editor",
        )
        if st.button(
            "💾 Guardar cambios del historial de Molienda",
            use_container_width=True,
            disabled=not confirmado_mol,
            key="guardar_historial_molienda",
        ):
            filas_mol = df_mol_editado.drop(
                columns=["merma_kg", "merma_pct"], errors="ignore"
            ).to_dict("records")
            database.sincronizar_historial_molienda(originales_mol, filas_mol)
            st.success("Historial de Molienda actualizado.")
            st.rerun()
        df_mol_exportar = df_mol_editado
    else:
        df_mol_exportar = df_mol
        st.dataframe(df_mol_exportar, use_container_width=True, hide_index=True)

    df_grafico = pd.DataFrame([
        {"Concepto": "Kg Bruto", "Kilogramos": pd.to_numeric(df_mol_exportar["kg_bruto"], errors="coerce").fillna(0).sum()},
        {"Concepto": "Kg Fino", "Kilogramos": pd.to_numeric(df_mol_exportar["kg_fino"], errors="coerce").fillna(0).sum()},
        {"Concepto": "Merma (kg)", "Kilogramos": pd.to_numeric(df_mol_exportar["merma_kg"], errors="coerce").fillna(0).sum()},
    ])
    figura_molienda = px.bar(
        df_grafico, x="Concepto", y="Kilogramos", text="Kilogramos",
        title="Comparación Kg Bruto, Kg Fino y Merma",
    )
    st.plotly_chart(figura_molienda, use_container_width=True)

    export_mol = df_mol_exportar.copy()
    if not export_mol.empty:
        fila_total = {"id":"TOTAL","fecha":"","turno":"","numero_lote":"","operador":"","observaciones":""}
        for columna in ["kg_bruto","kg_fino","merma_kg","merma_pct","big_bags","densidad_aparente"]:
            if columna in export_mol:
                fila_total[columna] = pd.to_numeric(export_mol[columna], errors="coerce").fillna(0).sum()
        export_mol = pd.concat([export_mol, pd.DataFrame([fila_total])], ignore_index=True)
    cm1, cm2 = st.columns(2)
    with cm1:
        st.download_button(
            "📊 Descargar Historial Molienda en Excel (.xlsx)",
            data=excel_bytes(export_mol),
            file_name="historial_produccion_molienda.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="historial_molienda_excel",
        )
    with cm2:
        st.download_button(
            "📄 Descargar Historial Molienda en PDF (No editable)",
            data=pdf_bytes(export_mol, "HISTORIAL DE PRODUCCIÓN DE MOLIENDA"),
            file_name="historial_produccion_molienda.pdf",
            mime="application/pdf",
            key="historial_molienda_pdf",
        )

# Pestaña IA
with pestañas[4]:
    st.subheader("🤖 Asistente IA y Gráficos")
    consulta=st.chat_input("Pregunte por inventario, consumos, producción o molienda")
    if consulta:
        recep=database.listar_recepciones()
        cons=database.listar_consumos()
        prod=database.listar_produccion()
        mol=database.listar_molienda()
        saldos=database.calcular_saldo_almacen(recep,cons)
        st.chat_message("assistant").write(
            f"Resumen ejecutivo:\n- Inventario principal: "
            + ", ".join(f"{n}: {v:,.2f}" for n,v in saldos.items())
            + f"\n- Producción Granulación: {len(prod)} registros."
            f"\n- Producción Molienda: {len(mol)} registros."
            f"\n- Consumidos de materias primas: {len(cons)} registros.")
        if cons:
            df_g=pd.DataFrame(cons)
            st.bar_chart(df_g[[c for c in ["carbonato_calcio_kg","dolomita_kg","melaza_kg","lignosulfonato_kg","oxido_magnesio_kg","yeso_kg","agua_l"] if c in df_g]],use_container_width=True)
        if prod:
            df_p=pd.DataFrame(prod)
            st.line_chart(df_p.set_index("fecha")[["producto_estandar_kg","fino_kg","grueso_kg"]],use_container_width=True)
