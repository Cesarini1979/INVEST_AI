from datetime import datetime
from uuid import uuid4

import pandas as pd
import streamlit as st

from config import CRYPTOS, STOCKS
from modules.alerts_system import (
    CLASIFICACIONES_ALERTA,
    CONDICIONES_DISPONIBLES,
    PosicionActivo,
    ReglaAlerta,
    cargar_posiciones,
    cargar_reglas,
    evaluar_alertas,
    guardar_posiciones,
    guardar_reglas,
)
from modules.backtesting import ejecutar_simulacion_historica
from modules.market_data import get_market_snapshot
from modules.opportunity_detector import (
    PERIODOS_OPORTUNIDAD,
    detectar_oportunidades_mercado,
)
from modules.technical_analysis import (
    analyze_asset,
    get_analysis_summary,
)


# ==========================================
# CONFIGURACION GENERAL
# ==========================================

st.set_page_config(
    page_title="INVEST AI | Intelligent Investment",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# DISEÑO VISUAL ORIGINAL
# ==========================================

st.markdown("""
<style>

.stApp {
    background: #0B1120;
    color: #F8FAFC;
}

[data-testid="stSidebar"] {
    background: #111B2E;
}

.main-title {
    font-size: 36px;
    font-weight: 800;
    color: #FFFFFF;
}

.subtitle {
    color: #CBD5E1;
    margin-bottom: 20px;
}

.section-title {
    color: #38BDF8;
    font-size: 22px;
    font-weight: 700;
    margin-top: 24px;
    margin-bottom: 10px;
}

/* METRICAS */

[data-testid="stMetricValue"] {
    color: #FFFFFF !important;
    font-weight: 800 !important;
}

[data-testid="stMetricLabel"] {
    color: #7DD3FC !important;
    font-weight: 700 !important;
}

/* SUBIDAS */

[data-testid="stMetricDelta"] > div {
    color: #00E676 !important;
    font-weight: 700 !important;
}

/* BAJADAS */

[data-testid="stMetricDelta"]:has(svg[data-testid="stMetricDeltaIcon-Down"]) > div,
[data-testid="stMetricDelta"]:has(svg[data-testid="stMetricDeltaIcon-Down"]) {
    color: #FF5252 !important;
}

/* BOTONES */

div.stButton > button {
    background: linear-gradient(135deg, #2563EB, #0EA5E9) !important;
    color: #FFFFFF !important;
    border: none !important;
    font-weight: 700 !important;
    border-radius: 8px !important;
}

div.stButton > button:hover {
    background: linear-gradient(135deg, #1D4ED8, #0284C7) !important;
    color: #FFFFFF !important;
}

/* SELECTOR */

div[data-baseweb="select"] {
    border-radius: 8px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# ESTADO DE ALERTAS EN SESION
# ==========================================

if "reglas_alertas" not in st.session_state:
    st.session_state.reglas_alertas = cargar_reglas(CRYPTOS, STOCKS)


# ==========================================
# CONSULTAS DE DATOS
# ==========================================

@st.cache_data(ttl=300)
def cargar_mercado():
    return get_market_snapshot()


@st.cache_data(ttl=300)
def cargar_resumen_tecnico():
    return get_analysis_summary()


@st.cache_data(ttl=300)
def cargar_detalle_tecnico(asset, asset_type, periodo):
    return analyze_asset(asset, asset_type, periodo)


@st.cache_data(ttl=300)
def cargar_oportunidades(periodo_etiqueta, filtro_clasificacion):
    return detectar_oportunidades_mercado(
        analizar_fn=analyze_asset,
        cryptos=CRYPTOS,
        stocks=STOCKS,
        periodo_etiqueta=periodo_etiqueta,
        filtro_clasificacion=filtro_clasificacion
    )


@st.cache_data(ttl=300)
def cargar_simulacion(asset_id, asset_type, activo_etiqueta, periodo_etiqueta, capital_inicial, comision_pct):
    return ejecutar_simulacion_historica(
        analizar_fn=analyze_asset,
        asset_id=asset_id,
        asset_type=asset_type,
        activo_etiqueta=activo_etiqueta,
        periodo_etiqueta=periodo_etiqueta,
        capital_inicial=capital_inicial,
        comision_pct=comision_pct,
    )


def obtener_catalogo_activos():
    catalogo = {}
    for _, crypto_id in CRYPTOS.items():
        cid = str(crypto_id).lower()
        if cid == "bitcoin":
            catalogo["Bitcoin (BTC)"] = (crypto_id, "Cripto")
        elif cid == "ethereum":
            catalogo["Ethereum (ETH)"] = (crypto_id, "Cripto")
        else:
            catalogo[f"{str(crypto_id).capitalize()} ({str(crypto_id).upper()})"] = (crypto_id, "Cripto")

    for _, ticker in STOCKS.items():
        tk = str(ticker).upper()
        if tk == "AAPL":
            catalogo["Apple (AAPL)"] = (ticker, "Acción")
        elif tk == "NVDA":
            catalogo["NVIDIA (NVDA)"] = (ticker, "Acción")
        else:
            catalogo[f"{tk} ({tk})"] = (ticker, "Acción")

    preferidos = ["Bitcoin (BTC)", "Ethereum (ETH)", "Apple (AAPL)", "NVIDIA (NVDA)"]
    ordenados = [k for k in preferidos if k in catalogo] + [k for k in catalogo if k not in preferidos]
    return catalogo, ordenados


# ==========================================
# ESTILO PARA TABLA DE ACTIVOS
# ==========================================

def estilizar_tabla_activos(df):

    def color_cambio(val):

        s = str(val).strip()

        if s.startswith("+"):
            return "color: #00E676; font-weight: 700;"

        if s.startswith("-"):
            return "color: #FF5252; font-weight: 700;"

        return "color: #E2E8F0;"

    def color_tipo(val):

        s = str(val).strip().lower()

        if "cripto" in s:
            return "color: #FBBF24; font-weight: 700;"

        if "acción" in s or "accion" in s:
            return "color: #38BDF8; font-weight: 700;"

        return "color: #E2E8F0;"

    return (
        df.style
        .set_properties(
            subset=["Activo"],
            **{"color": "#FFFFFF", "font-weight": "700"}
        )
        .set_properties(
            subset=["Precio USD"],
            **{"color": "#34D399", "font-weight": "700"}
        )
        .map(color_tipo, subset=["Tipo"])
        .map(color_cambio, subset=["Cambio 24h"])
    )


# ==========================================
# MENU LATERAL
# ==========================================

with st.sidebar:

    st.markdown("# 📊 INVEST AI")

    st.caption("INTELLIGENT INVESTMENT SYSTEM")

    st.markdown("---")

    opcion = st.radio(
        "NAVEGACIÓN",
        [
            "Panel principal",
            "Análisis de mercados",
            "Oportunidades de inversión",
            "Alertas",
            "Pruebas y simulación"
        ]
    )

    st.markdown("---")

    st.markdown("### ESTADO DEL SISTEMA")

    st.success("Aplicación funcionando")

    st.caption("Versión 1.4 · Fase 5")


# ==========================================
# ENCABEZADO
# ==========================================

st.markdown(
    '<div class="main-title">INVEST AI</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Plataforma inteligente de análisis de inversiones'
    '</div>',
    unsafe_allow_html=True
)

st.markdown("---")


# ==========================================
# ACTUALIZAR INFORMACION
# ==========================================

col_refresh, col_time = st.columns([1, 3])

with col_refresh:

    if st.button("🔄 Actualizar mercado"):

        cargar_mercado.clear()

        cargar_resumen_tecnico.clear()

        cargar_detalle_tecnico.clear()

        cargar_oportunidades.clear()

        cargar_simulacion.clear()

        st.rerun()

with col_time:

    st.caption(
        "Última consulta de esta sesión: "
        + datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    )


# ==========================================
# PANEL PRINCIPAL
# ==========================================

if opcion == "Panel principal":

    try:

        with st.spinner("Consultando información del mercado..."):

            mercado = cargar_mercado()

        if mercado.empty:

            st.warning("No se recibieron datos del mercado.")

        else:

            mercado["precio_usd"] = pd.to_numeric(
                mercado["precio_usd"],
                errors="coerce"
            )

            mercado["cambio_24h_pct"] = pd.to_numeric(
                mercado["cambio_24h_pct"],
                errors="coerce"
            )

            mercado_valido = mercado.dropna(
                subset=["precio_usd"]
            )

            st.markdown(
                '<div class="section-title">'
                'Resumen del mercado'
                '</div>',
                unsafe_allow_html=True
            )

            total_activos = len(mercado_valido)

            total_cripto = len(
                mercado_valido[
                    mercado_valido["tipo"] == "Cripto"
                ]
            )

            total_acciones = len(
                mercado_valido[
                    mercado_valido["tipo"] == "Acción"
                ]
            )

            c1, c2, c3, c4 = st.columns(4)

            c1.metric("Activos disponibles", total_activos)

            c2.metric("Criptomonedas", total_cripto)

            c3.metric("Acciones", total_acciones)

            c4.metric("Estado", "Conectado")

            st.markdown(
                '<div class="section-title">'
                'Precios actuales del mercado'
                '</div>',
                unsafe_allow_html=True
            )

            columnas = st.columns(4)

            for i, (_, fila) in enumerate(
                mercado_valido.iterrows()
            ):

                with columnas[i % 4]:

                    cambio = fila["cambio_24h_pct"]

                    if pd.notna(cambio):

                        st.metric(
                            label=fila["activo"].upper(),
                            value=f"${fila['precio_usd']:,.2f} USD",
                            delta=f"{cambio:+.2f}%"
                        )

                    else:

                        st.metric(
                            label=fila["activo"].upper(),
                            value=f"${fila['precio_usd']:,.2f} USD"
                        )

            st.markdown(
                '<div class="section-title">'
                'Detalle de activos'
                '</div>',
                unsafe_allow_html=True
            )

            tabla = mercado.copy()

            tabla["precio_usd"] = tabla["precio_usd"].apply(
                lambda x: f"${x:,.2f}"
                if pd.notna(x) else "No disponible"
            )

            tabla["cambio_24h_pct"] = tabla[
                "cambio_24h_pct"
            ].apply(
                lambda x: f"{x:+.2f}%"
                if pd.notna(x) else "No disponible"
            )

            tabla_renombrada = tabla.rename(columns={
                "activo": "Activo",
                "tipo": "Tipo",
                "precio_usd": "Precio USD",
                "cambio_24h_pct": "Cambio 24h"
            })

            st.dataframe(
                estilizar_tabla_activos(tabla_renombrada),
                use_container_width=True,
                hide_index=True
            )

            st.info(
                "Los datos de criptomonedas y acciones pueden tener "
                "diferentes horarios de actualización."
            )

    except Exception as error:

        st.error("No fue posible consultar los datos del mercado.")

        st.exception(error)

        st.warning(
            "Verifica la conexión a Internet y las fuentes de datos."
        )


# ==========================================
# ANALISIS TECNICO DE MERCADOS
# ==========================================

elif opcion == "Análisis de mercados":

    st.header("📈 Análisis técnico de mercados")
    st.write(
        "Analiza Bitcoin, Ethereum, Apple y NVIDIA con indicadores "
        "técnicos y períodos históricos configurables."
    )

    try:
        with st.spinner("Calculando indicadores técnicos..."):
            resumen = cargar_resumen_tecnico()

        if resumen.empty:
            st.warning("No se encontraron datos técnicos disponibles.")
        else:
            st.markdown(
                '<div class="section-title">Resumen de indicadores técnicos</div>',
                unsafe_allow_html=True
            )

            tabla_tecnica = resumen.rename(columns={
                "activo": "Activo",
                "tipo": "Tipo",
                "precio_usd": "Precio USD",
                "rsi_14": "RSI 14",
                "macd": "MACD",
                "sma_20": "SMA 20",
                "sma_50": "SMA 50",
                "tendencia": "Tendencia"
            })

            st.dataframe(
                tabla_tecnica,
                use_container_width=True,
                hide_index=True
            )

            st.markdown("---")
            st.markdown(
                '<div class="section-title">Análisis individual de activos</div>',
                unsafe_allow_html=True
            )

            activos_disponibles = {}
            for crypto_id in CRYPTOS.values():
                nombre = "Bitcoin" if crypto_id.lower() == "bitcoin" else (
                    "Ethereum" if crypto_id.lower() == "ethereum" else crypto_id.upper()
                )
                activos_disponibles[f"{nombre} - Criptomoneda"] = (crypto_id, "Cripto")

            for ticker in STOCKS.values():
                nombre = {"AAPL": "Apple", "NVDA": "NVIDIA"}.get(ticker.upper(), ticker.upper())
                activos_disponibles[f"{nombre} - Acción"] = (ticker, "Acción")

            nombres_preferidos = [
                nombre for nombre in [
                    "Bitcoin - Criptomoneda",
                    "Ethereum - Criptomoneda",
                    "Apple - Acción",
                    "NVIDIA - Acción"
                ] if nombre in activos_disponibles
            ]
            opciones_activos = nombres_preferidos + [
                nombre for nombre in activos_disponibles if nombre not in nombres_preferidos
            ]

            col_activo, col_periodo = st.columns(2)
            with col_activo:
                seleccion = st.selectbox(
                    "Selecciona el activo:",
                    opciones_activos,
                    key="analisis_activo"
                )

            periodos = {
                "Día": "día",
                "Semana": "semana",
                "Mes": "mes",
                "Trimestre": "trimestre",
                "Semestre": "semestre",
                "Año": "año"
            }
            with col_periodo:
                periodo = st.selectbox(
                    "Filtrar historial por:",
                    list(periodos.keys()),
                    index=5,
                    key="analisis_periodo"
                )

            asset, asset_type = activos_disponibles[seleccion]

            with st.spinner(f"Cargando historial de {seleccion} para el período seleccionado..."):
                resultado = cargar_detalle_tecnico(asset, asset_type, periodos[periodo])

            historial = resultado["historial"]

            if historial.empty:
                st.warning("No hay datos disponibles para el período seleccionado.")
            else:
                st.markdown("### Indicadores principales")
                m1, m2, m3, m4, m5 = st.columns(5)

                m1.metric("Precio USD", f"${resultado['precio_usd']:,.2f}")
                m2.metric(
                    "RSI 14",
                    resultado["rsi_14"] if resultado["rsi_14"] is not None else "No disponible"
                )
                m3.metric(
                    "SMA 20",
                    f"${resultado['sma_20']:,.2f}" if resultado["sma_20"] is not None else "No disponible"
                )
                m4.metric(
                    "SMA 50",
                    f"${resultado['sma_50']:,.2f}" if resultado["sma_50"] is not None else "No disponible"
                )
                m5.metric(
                    "MACD",
                    f"{resultado['macd']:,.4f}" if resultado["macd"] is not None else "No disponible"
                )

                st.markdown("### Tendencia detectada")
                if resultado["tendencia"] == "Tendencia alcista":
                    st.success("📈 " + resultado["tendencia"])
                elif resultado["tendencia"] == "Tendencia bajista":
                    st.error("📉 " + resultado["tendencia"])
                else:
                    st.info("➡️ " + resultado["tendencia"])

                st.caption(
                    f"Activo: {seleccion} | Período consultado: {periodo} | "
                    f"Registros: {len(historial)}"
                )

                st.markdown("---")
                st.markdown("### 📊 Precio y medias móviles")
                columnas_precio = ["Close", "SMA20", "SMA50"]
                st.line_chart(
                    historial[columnas_precio].dropna(subset=["Close"]),
                    use_container_width=True
                )

                st.markdown("---")
                st.markdown("### RSI - Fuerza relativa")
                st.caption(
                    "RSI superior a 70: posible sobrecompra. "
                    "RSI inferior a 30: posible sobreventa."
                )
                st.line_chart(
                    historial[["RSI14"]].dropna(),
                    use_container_width=True
                )

                st.markdown("---")
                st.markdown("### MACD - Tendencia y momentum")
                st.line_chart(
                    historial[["MACD", "MACD_Signal"]].dropna(),
                    use_container_width=True
                )
                st.markdown("### Histograma MACD")
                st.bar_chart(
                    historial[["MACD_Hist"]].dropna(),
                    use_container_width=True
                )

                if periodo == "Año":
                    st.markdown("---")
                    st.markdown("### 📅 Comportamiento mensual del año")
                    mensual = historial[["Close"]].resample("M").last().dropna()
                    if not mensual.empty:
                        meses_es = {
                            1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
                            5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
                            9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
                        }
                        mensual.index = [meses_es[fecha.month] for fecha in mensual.index]
                        mensual = mensual.rename(columns={"Close": "Precio de cierre USD"})
                        st.bar_chart(mensual, use_container_width=True)
                        st.dataframe(
                            mensual.rename_axis("Mes").reset_index(),
                            use_container_width=True,
                            hide_index=True
                        )
                    else:
                        st.info("No hay suficientes datos para construir el resumen mensual.")

                with st.expander("Consultar historial completo de indicadores"):
                    st.dataframe(
                        historial.sort_index(ascending=False),
                        use_container_width=True
                    )

                st.info(
                    "Los indicadores técnicos son herramientas de análisis. "
                    "No garantizan resultados ni constituyen recomendaciones "
                    "automáticas de compra o venta."
                )

    except Exception as error:
        st.error("No fue posible completar el análisis técnico.")
        st.exception(error)


# ==========================================
# OPORTUNIDADES DE INVERSION (FASE 3)
# ==========================================

elif opcion == "Oportunidades de inversión":

    st.header("🎯 Oportunidades de inversión")
    st.write(
        "Evaluación técnica multiseñal para Bitcoin, Ethereum, Apple y NVIDIA "
        "en distintos horizontes de tiempo. Herramienta orientativa, sin ejecución automática."
    )

    try:
        col_per, col_cls = st.columns([2, 2])
        with col_per:
            periodo_sel = st.selectbox(
                "Período de análisis:",
                list(PERIODOS_OPORTUNIDAD.keys()),
                index=2,
                key="oportunidades_periodo"
            )
        with col_cls:
            clasificacion_sel = st.selectbox(
                "Filtrar clasificación:",
                [
                    "Todos",
                    "Posible oportunidad alcista",
                    "Esperar",
                    "Riesgo bajista"
                ],
                key="oportunidades_clasificacion"
            )

        with st.spinner(f"Analizando señales técnicas para el período '{periodo_sel}'..."):
            oportunidades = cargar_oportunidades(periodo_sel, clasificacion_sel)

        if not oportunidades:
            st.info("No hay activos que coincidan con el filtro seleccionado.")
        else:
            cols_grid = st.columns(2)
            for idx, op in enumerate(oportunidades):
                with cols_grid[idx % 2]:
                    precio_txt = (
                        f"${op.precio_usd:,.2f} USD"
                        if op.precio_usd is not None
                        else "No disponible"
                    )
                    cambio_txt = (
                        f"{op.cambio_periodo_pct:+.2f}%"
                        if op.cambio_periodo_pct is not None
                        else "Sin variación calculada"
                    )
                    items_senales = "".join(
                        f"<li style='margin-bottom:4px; color:#E2E8F0;'>{s}</li>"
                        for s in op.senales
                    )

                    tarjeta_html = f"""<div style="background: linear-gradient(135deg, #17243A, #111B2E); border: 1px solid #263B59; border-left: 5px solid {op.color_estado}; border-radius: 13px; padding: 18px; margin-bottom: 16px;">
<div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
<div>
<span style="font-size:20px; font-weight:800; color:#FFFFFF;">{op.nombre} ({op.simbolo})</span>
<span style="margin-left:8px; font-size:12px; color:#94A3B8; font-weight:700;">{op.tipo} · {op.periodo_etiqueta}</span>
</div>
<span style="color:{op.color_estado}; font-weight:800; font-size:14px;">{op.clasificacion}</span>
</div>
<div style="margin-top:10px; font-size:18px; font-weight:700; color:#34D399;">{precio_txt}
<span style="font-size:13px; color:#CBD5E1; margin-left:12px;">Período ({op.periodo_etiqueta}): {cambio_txt}</span>
</div>
<p style="margin-top:10px; color:#F8FAFC; font-size:14px; line-height:1.45;">{op.explicacion}</p>
<div style="font-size:13px; font-weight:700; color:#7DD3FC; margin-top:8px;">Señales técnicas (Alcistas: {op.puntos_alcistas} | Bajistas: {op.puntos_bajistas}):</div>
<ul style="margin-top:6px; margin-bottom:8px; padding-left:18px; font-size:13px;">{items_senales}</ul>
<div style="font-size:11px; color:#94A3B8;">Último análisis: {op.fecha_analisis}</div>
</div>"""

                    st.markdown(tarjeta_html, unsafe_allow_html=True)

            st.info(
                "El detector combina múltiples indicadores técnicos como apoyo de análisis. "
                "No garantiza rendimientos ni ejecuta operaciones automáticas."
            )

    except Exception as error:
        st.error("No fue posible ejecutar el detector de oportunidades.")
        st.exception(error)


# ==========================================
# CENTRO DE ALERTAS (FASE 4)
# ==========================================

elif opcion == "Alertas":

    st.header("🔔 Centro de alertas")
    st.write(
        "Define condiciones personalizadas y registra si ya estás invirtiendo en cada activo "
        "para recibir avisos orientativos sobre cuándo evaluar invertir o cuándo vender."
    )

    catalogo_activos, nombres_activos = obtener_catalogo_activos()

    if "posiciones_activos" not in st.session_state:
        st.session_state.posiciones_activos = cargar_posiciones(nombres_activos)

    st.markdown(
        '<div class="section-title">Mi posición actual por activo</div>',
        unsafe_allow_html=True
    )
    st.caption(
        "Marca si ya estás invirtiendo en el activo (y opcionalmente tu precio de entrada en USD) "
        "para adaptar los avisos de venta o seguimiento."
    )

    cols_pos = st.columns(len(nombres_activos))
    posiciones_modificadas = False
    for idx_p, nombre_act in enumerate(nombres_activos):
        pos_actual = st.session_state.posiciones_activos.get(
            nombre_act,
            PosicionActivo(activo_etiqueta=nombre_act, invirtiendo=False, precio_entrada=None)
        )
        with cols_pos[idx_p]:
            esta_inv = st.checkbox(
                f"Invirtiendo en {nombre_act}",
                value=pos_actual.invirtiendo,
                key=f"pos_chk_{nombre_act}"
            )
            entrada_str = st.text_input(
                "Precio entrada USD (opcional)",
                value="" if pos_actual.precio_entrada is None else f"{pos_actual.precio_entrada}",
                placeholder="Ej. 60000",
                key=f"pos_ent_{nombre_act}"
            )
            nuevo_precio_ent = None
            if entrada_str.strip():
                try:
                    val_p = float(entrada_str.strip().replace(",", ""))
                    if val_p > 0:
                        nuevo_precio_ent = val_p
                except ValueError:
                    nuevo_precio_ent = pos_actual.precio_entrada

            if esta_inv != pos_actual.invirtiendo or nuevo_precio_ent != pos_actual.precio_entrada:
                st.session_state.posiciones_activos[nombre_act] = PosicionActivo(
                    activo_etiqueta=nombre_act,
                    invirtiendo=esta_inv,
                    precio_entrada=nuevo_precio_ent,
                )
                posiciones_modificadas = True

    if posiciones_modificadas:
        guardar_posiciones(st.session_state.posiciones_activos)

    st.markdown("---")
    st.markdown(
        '<div class="section-title">Crear nueva regla de alerta</div>',
        unsafe_allow_html=True
    )

    c_act, c_per, c_cond, c_val = st.columns([2, 1.5, 2.2, 1.8])

    with c_act:
        act_regla = st.selectbox("Activo:", nombres_activos, key="alerta_activo")
    with c_per:
        per_regla = st.selectbox(
            "Período:",
            list(PERIODOS_OPORTUNIDAD.keys()),
            index=2,
            key="alerta_periodo"
        )
    with c_cond:
        cond_regla = st.selectbox(
            "Condición:",
            CONDICIONES_DISPONIBLES,
            key="alerta_condicion"
        )
    with c_val:
        if cond_regla == "Clasificación de oportunidad igual a":
            val_regla = st.selectbox(
                "Clasificación objetivo:",
                CLASIFICACIONES_ALERTA,
                key="alerta_valor_cls"
            )
        else:
            val_defecto = {
                "Precio mayor o igual a (USD)": "65000",
                "Precio menor o igual a (USD)": "55000",
                "RSI 14 menor o igual a": "32",
                "RSI 14 mayor o igual a": "70",
                "Cambio % en período mayor o igual a": "5",
                "Cambio % en período menor o igual a": "-5",
            }.get(cond_regla, "0")
            val_regla = st.text_input(
                "Valor umbral:",
                value=val_defecto,
                key="alerta_valor_num"
            )

    if st.button("➕ Guardar regla de alerta"):
        asset_id, asset_type = catalogo_activos[act_regla]
        nueva = ReglaAlerta(
            id=str(uuid4())[:8],
            activo_etiqueta=act_regla,
            asset_id=asset_id,
            asset_type=asset_type,
            periodo_etiqueta=per_regla,
            condicion=cond_regla,
            valor_objetivo=str(val_regla).strip(),
            activa=True,
        )
        st.session_state.reglas_alertas.append(nueva)
        guardar_reglas(st.session_state.reglas_alertas)
        st.success(f"Regla agregada para {act_regla}.")
        st.rerun()

    st.markdown("---")
    st.markdown(
        '<div class="section-title">Avisos activados (Condiciones cumplidas)</div>',
        unsafe_allow_html=True
    )

    try:
        with st.spinner("Evaluando condiciones de alertas..."):
            alertas_disparadas = evaluar_alertas(
                reglas=st.session_state.reglas_alertas,
                analizar_fn=analyze_asset,
                cryptos=CRYPTOS,
                stocks=STOCKS,
                posiciones=st.session_state.posiciones_activos,
            )

        if not alertas_disparadas:
            st.info(
                "Ninguna regla activa cumple sus condiciones en este momento."
            )
        else:
            for al in alertas_disparadas:
                alerta_html = f"""<div style="background: linear-gradient(135deg, #17243A, #111B2E); border: 1px solid #263B59; border-left: 5px solid {al.color_borde}; border-radius: 12px; padding: 14px 18px; margin-bottom: 12px;">
<div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
<span style="font-size:16px; font-weight:800; color:#FFFFFF;">🚨 {al.activo_etiqueta} · {al.periodo_etiqueta}</span>
<span style="font-size:14px; font-weight:800; color:{al.color_borde};">Valor actual: {al.valor_actual_texto}</span>
</div>
<div style="margin-top:4px; font-size:12px; font-weight:700; color:#7DD3FC;">{al.estado_posicion_txt}</div>
<p style="margin-top:6px; margin-bottom:6px; color:#F8FAFC; font-size:14px;">{al.mensaje}</p>
<p style="margin-top:4px; margin-bottom:6px; color:#FBBF24; font-size:13px; font-weight:600;">💡 {al.accion_sugerida}</p>
<div style="font-size:11px; color:#94A3B8;">Detectada: {al.fecha_deteccion}</div>
</div>"""
                st.markdown(alerta_html, unsafe_allow_html=True)

            st.caption(
                "Las indicaciones de invertir, mantener o vender son orientativas basadas en reglas técnicas "
                "y no constituyen asesoría financiera ni ejecución automática."
            )

    except Exception as error:
        st.error("No fue posible evaluar las alertas.")
        st.exception(error)

    st.markdown("---")
    st.markdown(
        '<div class="section-title">Reglas configuradas</div>',
        unsafe_allow_html=True
    )

    if not st.session_state.reglas_alertas:
        st.info("No hay reglas configuradas aún.")
    else:
        for idx, r in enumerate(st.session_state.reglas_alertas):
            col_info, col_toggle, col_del = st.columns([5, 1.5, 1])
            estado_txt = "Activa" if r.activa else "Pausada"
            color_txt = "#00E676" if r.activa else "#94A3B8"

            with col_info:
                st.markdown(
                    f"**{r.activo_etiqueta}** ({r.periodo_etiqueta}) — "
                    f"`{r.condicion}` **{r.valor_objetivo}** "
                    f"<span style='color:{color_txt}; font-weight:700;'>[{estado_txt}]</span>",
                    unsafe_allow_html=True
                )
            with col_toggle:
                if st.button("Pausar" if r.activa else "Activar", key=f"toggle_{r.id}_{idx}"):
                    st.session_state.reglas_alertas[idx].activa = not r.activa
                    guardar_reglas(st.session_state.reglas_alertas)
                    st.rerun()
            with col_del:
                if st.button("🗑️", key=f"del_{r.id}_{idx}"):
                    st.session_state.reglas_alertas.pop(idx)
                    guardar_reglas(st.session_state.reglas_alertas)
                    st.rerun()


# ==========================================
# PRUEBAS Y SIMULACION HISTORICA (FASE 5)
# ==========================================

elif opcion == "Pruebas y simulación":

    st.header("🧪 Pruebas y simulación histórica (Backtesting)")
    st.write(
        "Valida el comportamiento histórico de las señales en Bitcoin, Ethereum, Apple y NVIDIA "
        "mediante simulación antes de considerar capital real. No garantiza resultados futuros."
    )

    catalogo_activos, nombres_activos = obtener_catalogo_activos()

    col_s1, col_s2, col_s3, col_s4 = st.columns([2, 1.5, 1.5, 1.5])
    with col_s1:
        act_sim = st.selectbox("Activo a validar:", nombres_activos, key="sim_activo")
    with col_s2:
        per_sim = st.selectbox(
            "Período histórico:",
            list(PERIODOS_OPORTUNIDAD.keys()),
            index=5,
            key="sim_periodo"
        )
    with col_s3:
        cap_ini = st.number_input(
            "Capital inicial (USD):",
            min_value=100.0,
            max_value=1000000.0,
            value=1000.0,
            step=100.0,
            key="sim_capital"
        )
    with col_s4:
        com_pct = st.number_input(
            "Comisión (%):",
            min_value=0.0,
            max_value=5.0,
            value=0.1,
            step=0.05,
            key="sim_comision"
        )

    asset_id, asset_type = catalogo_activos[act_sim]

    try:
        with st.spinner(f"Simulando estrategia sobre {act_sim} ({per_sim})..."):
            sim = cargar_simulacion(
                asset_id=asset_id,
                asset_type=asset_type,
                activo_etiqueta=act_sim,
                periodo_etiqueta=per_sim,
                capital_inicial=float(cap_ini),
                comision_pct=float(com_pct),
            )

        st.markdown(
            '<div class="section-title">Resultados de la simulación</div>',
            unsafe_allow_html=True
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "Capital final simulado",
            f"${sim.capital_final:,.2f} USD",
            delta=f"{sim.retorno_estrategia_pct:+.2f}%"
        )
        m2.metric(
            "Buy & Hold (Referencia)",
            f"{sim.retorno_buy_hold_pct:+.2f}%"
        )
        m3.metric(
            "Drawdown máximo",
            f"{sim.max_drawdown_pct:.2f}%"
        )
        m4.metric(
            "Tasa de acierto (Win rate)",
            f"{sim.win_rate_pct:.1f}%",
            delta=f"{sim.operaciones_ganadoras}/{sim.total_operaciones} cierres"
        )

        st.info(sim.resumen_texto)

        if not sim.curva_capital.empty:
            st.markdown(
                '<div class="section-title">Evolución del capital: Estrategia vs. Buy & Hold</div>',
                unsafe_allow_html=True
            )
            st.line_chart(sim.curva_capital, use_container_width=True)

        st.markdown(
            '<div class="section-title">Historial de operaciones simuladas</div>',
            unsafe_allow_html=True
        )
        if sim.registro_operaciones.empty:
            st.warning(
                "No se ejecutaron operaciones cerradas bajo este criterio en el período seleccionado. "
                "Prueba cambiar el período (por ejemplo, a 'Año' o 'Semestre')."
            )
        else:
            st.dataframe(
                sim.registro_operaciones,
                use_container_width=True,
                hide_index=True
            )

        st.warning(
            "Recordatorio de validación: el backtesting es una simulación sobre datos pasados "
            "y no contempla slippage ni eventos imprevistos del mercado."
        )

    except Exception as error:
        st.error("No fue posible ejecutar la simulación histórica.")
        st.exception(error)


# ==========================================
# PIE DE PAGINA
# ==========================================

st.markdown("---")

st.markdown(
    "<center>INVEST AI © 2026 | Intelligent Investment Analysis Platform"
    "<br>Sistema de análisis y apoyo a decisiones de inversión.</center>",
    unsafe_allow_html=True
)