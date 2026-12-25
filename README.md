# control-granulacion-planta
plicación web industrial para digitalizar el control de producción de granulación, consumo de materias primas (Núcleo 3 y 5) y recepción de almacén.
# Control de Granulación de Planta

Aplicación web industrial para digitalizar cuatro formatos operativos de una
planta de granulación de fertilizantes minerales. Utiliza datos de prueba
genéricos y no contiene información confidencial.

## Módulos

- **Almacén de Granulación:** inventario/Kardex automático y solicitud múltiple.
- **Consumo de Materias Primas:** composición dinámica por núcleo.
- **Producción de Granulación y Molienda:** registros operativos y porcentajes.
- **Asistente IA y Gráficos:** resumen ejecutivo basado en los datos locales.

1. **Recepción Almacén -> Granulación:** registra formato, turno, núcleo,
   materia prima, unidad, cantidades, remisión, responsables y observaciones.
   Advierte cuando la cantidad recibida es menor que la solicitada.
2. **Consumo Núcleo 3:** registra carbonato de calcio, melaza,
   lignosulfonato, óxido de magnesio, yeso y agua.
3. **Consumo Núcleo 5:** registra dolomita, melaza, lignosulfonato, óxido de
   magnesio, yeso y agua.
4. **Producción del Turno:** registra tiempos, temperatura, salidas,
   rendimiento, operador y firmas digitales.

## Instalación

Se recomienda Python 3.10 o superior.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Ejecución

Desde la raíz del proyecto:

```powershell
streamlit run app_granulacion.py
```

Abra la dirección que muestre Streamlit, normalmente
`http://localhost:8501`.

## Base de datos

La aplicación usa PostgreSQL permanentemente cuando encuentra `DATABASE_URL`
en las variables de entorno o en `.streamlit/secrets.toml`. En ese modo,
SQLAlchemy administra las conexiones y `psycopg2-binary` se comunica con la
base remota.

Si no existe `DATABASE_URL`, la aplicación crea automáticamente
`granulacion_planta.db` como respaldo SQLite local y activa
`PRAGMA foreign_keys = ON`. Si una tabla está vacía, se agregan dos registros
de demostración mediante `sembrar_datos_demo()`.

Para PostgreSQL en Streamlit Community Cloud, configure:

```toml
DATABASE_URL = "postgresql://usuario:contraseña@host:5432/base"
```

El archivo `.streamlit/secrets.toml` debe contenerse fuera de Git y ya está
incluido en `.gitignore`. `.streamlit/config.toml` sí puede versionarse.

Las tablas son `recepciones_almacen`, `consumo_materias_primas` y
`produccion_turno`. Los datos demostrativos pueden modificarse desde los
formularios.

## Uso

- Seleccione una pestaña y complete el formulario.
- Presione el botón de guardar correspondiente.
- Use los filtros de mes y núcleo para consultar históricos.
- Use los botones de descarga para exportar archivos CSV compatibles con
  Excel (`utf-8-sig`, separador `;`).

## Pruebas

Ejecute las pruebas unitarias con:

```powershell
pytest -q
```

Las pruebas cubren el total de producción, la diferencia de recepción y el
guardado de consumos de los Núcleos 3 y 5.
