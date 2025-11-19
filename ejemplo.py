import streamlit as st
import pandas as pd
import mysql.connector
import plotly.express as px

# --- 1. Configuración de la Base de Datos ---
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '', 
    'database': '07112025'
}

# --- Configuración de la Página de Streamlit ---
st.set_page_config(page_title="Dashboard de ODS", layout="wide")
st.title("📊 Reportes de Órdenes de Servicio")

# --- 2. Filtros Interactivos (Widgets) ---
st.sidebar.header("Filtros Globales")
ano_seleccionado = st.sidebar.selectbox('Selecciona el Año:', [2025, 2024, 2023, 2022])

meses_opciones = {
    0: 'Año Completo', 1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril',
    5: 'Mayo', 6: 'Junio', 7: 'Julio', 8: 'Agosto', 9: 'Septiembre',
    10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre'
}
mes_seleccionado = st.sidebar.selectbox(
    'Selecciona el Mes:',
    options=list(meses_opciones.keys()),
    format_func=lambda x: meses_opciones[x]
)

# --- 3. Construcción de Consultas Dinámicas ---

# A) Filtros que obedecen al MES seleccionado (para reportes detallados)
params_generales = [ano_seleccionado]
where_clause_generica = "WHERE YEAR(Fecha) = %s"
if mes_seleccionado != 0:
    where_clause_generica += " AND MONTH(Fecha) = %s"
    params_generales.append(mes_seleccionado)

params_ods = [ano_seleccionado]
where_clause_ods = "WHERE YEAR(o.Fecha) = %s"
if mes_seleccionado != 0:
    where_clause_ods += " AND MONTH(o.Fecha) = %s"
    params_ods.append(mes_seleccionado)

# B) Filtro EXCLUSIVO de AÑO (para la gráfica de Afluencia Mensual)
params_anual = [ano_seleccionado]
where_clause_anual = "WHERE YEAR(o.Fecha) = %s"


# --- 4. Definición de Consultas SQL ---

# Gráfico 1: Afluencia Mensual
sql_afluencia = f"""
SELECT 
    MONTH(o.Fecha) as Mes_Num,
    COUNT(o.Idods) as Total_Equipos
FROM ods o
{where_clause_anual}
GROUP BY Mes_Num
ORDER BY Mes_Num
"""

# Gráfico: Ingresos (KPI y Evolución) - ¡SOLO INGRESOS!
sql_total_ingresos = f"SELECT SUM(Costo) as Total FROM ingresos {where_clause_generica}"
sql_ingresos_diarios = f"""
SELECT Fecha, SUM(Costo) as Monto FROM ingresos {where_clause_generica} GROUP BY Fecha ORDER BY Fecha
"""

# Gráfico: Asesores
sql_asesores = f"""
SELECT 
    p.Nombre, 
    COUNT(o.Idods) as Total_Ordenes
FROM ods o
JOIN personal p ON o.Idasesor = p.Idasesor
{where_clause_ods}
GROUP BY p.Nombre
ORDER BY Total_Ordenes DESC
"""

# Gráfico: Tipos
sql_tipos = f"""
SELECT 
    o.Tipo, 
    COUNT(o.Idods) as Total
FROM ods o
{where_clause_ods}
GROUP BY o.Tipo
HAVING o.Tipo IS NOT NULL AND o.Tipo != ''
ORDER BY Total DESC
LIMIT 15
"""

# Gráfico: Marca y Modelo
sql_marca_modelo = f"""
SELECT 
    CONCAT(o.Marca, ' ', o.Modelo) as Marca_Modelo, 
    COUNT(o.Idods) as Total
FROM ods o
{where_clause_ods}
GROUP BY o.Marca, o.Modelo
HAVING o.Marca IS NOT NULL AND o.Marca != '' AND o.Modelo IS NOT NULL AND o.Modelo != ''
ORDER BY Total DESC
LIMIT 15
"""

# Gráfico: Estatus (Limpiado)
sql_status = f"""
SELECT 
    CASE 
        WHEN Status LIKE 'REVISI%' OR Status LIKE 'Revi%' THEN 'Revision'
        WHEN Status LIKE 'REVISIÃ“N%' THEN 'Revision'
        WHEN Status LIKE 'RevisiÃ³n%' THEN 'Revision'
        ELSE Status 
    END AS Status_Limpio,
    COUNT(Idods) as Total
FROM ods o
{where_clause_ods}
GROUP BY Status_Limpio
ORDER BY Total DESC
"""

# Gráfico: Ingresos por Asesor
sql_ingresos_asesor = f"""
SELECT 
    p.Nombre, 
    SUM(o.Total) as Total_Vendido
FROM ods o
JOIN personal p ON o.Idasesor = p.Idasesor
{where_clause_ods}
GROUP BY p.Nombre
ORDER BY Total_Vendido DESC
"""

# Gráficos: Uso y Reparación (Limpiado)
sql_uso = f"""
SELECT 
    o.Uso, 
    COUNT(o.Idods) as Total
FROM ods o
{where_clause_ods}
GROUP BY o.Uso
HAVING o.Uso IS NOT NULL AND o.Uso != ''
ORDER BY Total DESC
LIMIT 15
"""

sql_reparacion = f"""
SELECT 
    CASE 
        WHEN o.Reparacion LIKE 'REVISI%' THEN 'Revisión'
        WHEN o.Reparacion LIKE 'Revisi%' THEN 'Revisión'
        ELSE o.Reparacion 
    END AS Reparacion_Limpia,
    COUNT(o.Idods) as Total
FROM ods o
{where_clause_ods}
GROUP BY Reparacion_Limpia
HAVING Reparacion_Limpia IS NOT NULL AND Reparacion_Limpia != ''
ORDER BY Total DESC
LIMIT 15
"""

# --- 5. Conexión y Extracción de Datos ---
@st.cache_data
def cargar_datos(query, query_params):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        df = pd.read_sql_query(query, conn, params=query_params)
        conn.close()
        return df
    except mysql.connector.Error as e:
        st.error(f"Error al conectar o consultar MySQL: {e}")
        return pd.DataFrame()

# Cargar datos
df_afluencia = cargar_datos(sql_afluencia, params_anual)
df_total_ingresos = cargar_datos(sql_total_ingresos, params_generales)
df_ingresos_diarios = cargar_datos(sql_ingresos_diarios, params_generales)
df_asesores = cargar_datos(sql_asesores, params_ods)
df_tipos = cargar_datos(sql_tipos, params_ods)
df_marca_modelo = cargar_datos(sql_marca_modelo, params_ods)
df_status = cargar_datos(sql_status, params_ods)
df_ingresos_asesor = cargar_datos(sql_ingresos_asesor, params_ods)
df_uso = cargar_datos(sql_uso, params_ods)
df_reparacion = cargar_datos(sql_reparacion, params_ods)


# --- 6. Visualización en Streamlit ---

# --- SECCIÓN 1: SOLO INGRESOS ---
st.header("1. Reporte de Ingresos")
total_ingresos = df_total_ingresos['Total'].sum()

# KPI Principal
st.metric("Ingresos Totales", f"${total_ingresos:,.2f}")

# Gráfico de Evolución de Ingresos
if not df_ingresos_diarios.empty:
    fig_ingresos = px.line(
        df_ingresos_diarios,
        x='Fecha',
        y='Monto',
        title="Evolución Diaria de Ingresos ($)",
        labels={'Monto': 'Ingreso ($)', 'Fecha': 'Fecha'},
        markers=True 
    )
    fig_ingresos.update_traces(line_color='green')
    # ¡AQUÍ ESTÁ EL CAMBIO!
    st.plotly_chart(fig_ingresos, width="stretch") 
else:
    st.warning("No hay registros de ingresos para el período seleccionado.")

st.divider()

# --- SECCIÓN 2: AFLUENCIA MENSUAL ---
st.header(f"2. Afluencia de Equipos ({ano_seleccionado})")
st.write("Comparativa de equipos recibidos mes a mes (vista anual).")

if not df_afluencia.empty:
    mapa_meses = {
        1: 'Ene', 2: 'Feb', 3: 'Mar', 4: 'Abr', 5: 'May', 6: 'Jun',
        7: 'Jul', 8: 'Ago', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dic'
    }
    df_afluencia['Mes_Nombre'] = df_afluencia['Mes_Num'].map(mapa_meses)
    
    fig_afluencia = px.bar(
        df_afluencia,
        x='Mes_Nombre',
        y='Total_Equipos',
        title=f"Cantidad de Equipos por Mes ({ano_seleccionado})",
        labels={'Mes_Nombre': 'Mes', 'Total_Equipos': 'Cantidad'},
        text='Total_Equipos',
        color='Total_Equipos',
        color_continuous_scale='Blues'
    )
    fig_afluencia.update_traces(textposition='outside')
    # ¡CAMBIO!
    st.plotly_chart(fig_afluencia, width="stretch")
else:
    st.warning(f"No se encontraron órdenes para el año {ano_seleccionado}.")

st.divider()

# --- SECCIÓN 3: ESTATUS ---
st.header("3. Estatus de Órdenes")
if not df_status.empty:
    fig_status = px.pie(
        df_status,
        names='Status_Limpio',
        values='Total',
        title="Proporción de Estatus Actuales",
        hole=0.3
    )
    # ¡CAMBIO!
    st.plotly_chart(fig_status, width="stretch")
else:
    st.warning("No hay datos de Estatus.")

st.divider()

# --- SECCIÓN 4: ASESORES ---
st.header("4. Reportes de Asesores")
col_a, col_b = st.columns(2) 
with col_a:
    st.subheader("Órdenes por Asesor")
    if not df_asesores.empty:
        fig_asesores = px.bar(
            df_asesores,
            x='Nombre',
            y='Total_Ordenes',
            labels={'Nombre': 'Asesor', 'Total_Ordenes': 'Cantidad'}
        )
        # ¡CAMBIO!
        st.plotly_chart(fig_asesores, width="stretch")
with col_b:
    st.subheader("Ingresos por Asesor ($)")
    if not df_ingresos_asesor.empty:
        fig_ing_asesor = px.bar(
            df_ingresos_asesor,
            x='Nombre',
            y='Total_Vendido',
            labels={'Nombre': 'Asesor', 'Total_Vendido': 'Monto ($)'}
        )
        # ¡CAMBIO!
        st.plotly_chart(fig_ing_asesor, width="stretch")

st.divider()

# --- SECCIÓN 5: EQUIPOS ---
st.header("5. Reportes de Equipos")
col_c, col_d = st.columns(2)
with col_c:
    st.subheader("Top 15 Tipos")
    if not df_tipos.empty:
        fig_tipos = px.bar(
            df_tipos,
            x='Tipo',
            y='Total',
            labels={'Tipo': 'Equipo', 'Total': 'Cantidad'}
        )
        # ¡CAMBIO!
        st.plotly_chart(fig_tipos, width="stretch")
with col_d:
    st.subheader("Top 15 Marcas y Modelos")
    if not df_marca_modelo.empty:
        fig_marca_modelo = px.bar(
            df_marca_modelo,
            x='Marca_Modelo',
            y='Total',
            labels={'Marca_Modelo': 'Modelo', 'Total': 'Cantidad'}
        )
        # ¡CAMBIO!
        st.plotly_chart(fig_marca_modelo, width="stretch")

st.divider()

# --- SECCIÓN 6: SERVICIOS (Uso y Reparación) ---
st.header("6. Reportes de Servicio")
col_e, col_f = st.columns(2)
with col_e:
    st.subheader("Tipos de Uso Comunes")
    if not df_uso.empty:
        fig_uso = px.bar(
            df_uso,
            x='Uso',
            y='Total',
            labels={'Uso': 'Uso', 'Total': 'Cantidad'}
        )
        # ¡CAMBIO!
        st.plotly_chart(fig_uso, width="stretch")
with col_f:
    st.subheader("Reparaciones Frecuentes")
    if not df_reparacion.empty:
        fig_reparacion = px.bar(
            df_reparacion,
            x='Reparacion_Limpia',
            y='Total',
            labels={'Reparacion_Limpia': 'Reparación', 'Total': 'Cantidad'}
        )
        # ¡CAMBIO!
        st.plotly_chart(fig_reparacion, width="stretch")