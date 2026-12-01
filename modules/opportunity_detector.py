from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional

import pandas as pd

PERIODOS_OPORTUNIDAD: Dict[str, str] = {
    "Día": "día",
    "Semana": "semana",
    "Mes": "mes",
    "Trimestre": "trimestre",
    "Semestre": "semestre",
    "Año": "año",
}


@dataclass
class OportunidadActivo:
    nombre: str
    simbolo: str
    tipo: str
    periodo_etiqueta: str
    precio_usd: Optional[float]
    cambio_periodo_pct: Optional[float]
    clasificacion: str  # "Posible oportunidad alcista" | "Riesgo bajista" | "Esperar"
    color_estado: str
    puntos_alcistas: int
    puntos_bajistas: int
    senales: List[str]
    explicacion: str
    fecha_analisis: str


def _resolver_activos_base(cryptos: Dict[str, str], stocks: Dict[str, str]) -> List[tuple[str, str, str, str]]:
    """
    Devuelve una lista de tuplas: (nombre_visible, simbolo, id_o_ticker, tipo_activo)
    priorizando Bitcoin, Ethereum, Apple y NVIDIA.
    """
    activos: List[tuple[str, str, str, str]] = []

    for _, crypto_id in cryptos.items():
        cid_low = str(crypto_id).strip().lower()
        if cid_low == "bitcoin":
            activos.append(("Bitcoin", "BTC", crypto_id, "Cripto"))
        elif cid_low == "ethereum":
            activos.append(("Ethereum", "ETH", crypto_id, "Cripto"))
        else:
            activos.append((str(crypto_id).capitalize(), str(crypto_id).upper(), crypto_id, "Cripto"))

    for _, ticker in stocks.items():
        t_up = str(ticker).strip().upper()
        if t_up == "AAPL":
            activos.append(("Apple", "AAPL", ticker, "Acción"))
        elif t_up == "NVDA":
            activos.append(("NVIDIA", "NVDA", ticker, "Acción"))
        else:
            activos.append((t_up, t_up, ticker, "Acción"))

    return activos


def _evaluar_resultado_tecnico(
    nombre: str,
    simbolo: str,
    tipo: str,
    periodo_etiqueta: str,
    resultado: dict,
    fecha_str: str,
) -> OportunidadActivo:
    precio = resultado.get("precio_usd")
    precio_val = float(precio) if precio is not None and pd.notna(precio) else None

    rsi_val = resultado.get("rsi_14")
    rsi = float(rsi_val) if rsi_val is not None and pd.notna(rsi_val) else None

    sma20_val = resultado.get("sma_20")
    sma50_val = resultado.get("sma_50")
    sma20 = float(sma20_val) if sma20_val is not None and pd.notna(sma20_val) else None
    sma50 = float(sma50_val) if sma50_val is not None and pd.notna(sma50_val) else None

    macd_val = resultado.get("macd")
    macd = float(macd_val) if macd_val is not None and pd.notna(macd_val) else None

    tendencia = str(resultado.get("tendencia", "") or "").strip()
    historial = resultado.get("historial")

    puntos_alcistas = 0
    puntos_bajistas = 0
    senales: List[str] = []
    cambio_periodo_pct: Optional[float] = None
    cruce_alcista_confirmado = False

    # Cambio porcentual y cruces en el historial del período si existe columna Close
    if isinstance(historial, pd.DataFrame) and not historial.empty and "Close" in historial.columns:
        closes = pd.to_numeric(historial["Close"], errors="coerce").dropna()
        if len(closes) >= 2 and float(closes.iloc[0]) != 0:
            c_ini = float(closes.iloc[0])
            c_fin = float(closes.iloc[-1])
            cambio_periodo_pct = ((c_fin - c_ini) / c_ini) * 100.0
            if precio_val is None:
                precio_val = c_fin

            if cambio_periodo_pct >= 3.0:
                puntos_alcistas += 1
                senales.append(f"Variación positiva en {periodo_etiqueta.lower()}: {cambio_periodo_pct:+.2f}%.")
            elif cambio_periodo_pct <= -3.0:
                puntos_bajistas += 1
                senales.append(f"Variación negativa en {periodo_etiqueta.lower()}: {cambio_periodo_pct:+.2f}%.")
            else:
                senales.append(f"Movimiento moderado en {periodo_etiqueta.lower()}: {cambio_periodo_pct:+.2f}%.")

        if "SMA20" in historial.columns and "SMA50" in historial.columns:
            s20 = pd.to_numeric(historial["SMA20"], errors="coerce").dropna()
            s50 = pd.to_numeric(historial["SMA50"], errors="coerce").dropna()
            if len(s20) >= 2 and len(s50) >= 2:
                if float(s20.iloc[-2]) <= float(s50.iloc[-2]) and float(s20.iloc[-1]) > float(s50.iloc[-1]):
                    puntos_alcistas += 2
                    cruce_alcista_confirmado = True
                    senales.append("Cruce alcista reciente: SMA 20 superó a SMA 50.")
                elif float(s20.iloc[-2]) >= float(s50.iloc[-2]) and float(s20.iloc[-1]) < float(s50.iloc[-1]):
                    puntos_bajistas += 2
                    senales.append("Cruce bajista reciente: SMA 20 cayó por debajo de SMA 50.")

        if "MACD" in historial.columns and "MACD_Signal" in historial.columns:
            m_ser = pd.to_numeric(historial["MACD"], errors="coerce").dropna()
            sig_ser = pd.to_numeric(historial["MACD_Signal"], errors="coerce").dropna()
            if len(m_ser) >= 2 and len(sig_ser) >= 2:
                if float(m_ser.iloc[-2]) <= float(sig_ser.iloc[-2]) and float(m_ser.iloc[-1]) > float(sig_ser.iloc[-1]):
                    puntos_alcistas += 2
                    cruce_alcista_confirmado = True
                    senales.append("Cruce alcista del MACD por encima de su línea de señal.")
                elif float(m_ser.iloc[-2]) >= float(sig_ser.iloc[-2]) and float(m_ser.iloc[-1]) < float(sig_ser.iloc[-1]):
                    puntos_bajistas += 2
                    senales.append("Cruce bajista del MACD por debajo de su línea de señal.")

    # 1. RSI 14
    if rsi is not None:
        if rsi < 32:
            puntos_alcistas += 1
            senales.append(f"RSI 14 en {rsi:.1f} (zona de sobreventa / posible rebote).")
        elif rsi > 70:
            puntos_bajistas += 1
            senales.append(f"RSI 14 en {rsi:.1f} (zona de sobrecompra / posible corrección).")
        else:
            senales.append(f"RSI 14 en {rsi:.1f} (rango intermedio, sin extremo).")

    # 2. Medias móviles y posición del precio
    if sma20 is not None and sma50 is not None:
        if sma20 > sma50:
            puntos_alcistas += 1
            senales.append(f"SMA 20 (${sma20:,.2f}) por encima de SMA 50 (${sma50:,.2f}).")
        elif sma20 < sma50:
            puntos_bajistas += 1
            senales.append(f"SMA 20 (${sma20:,.2f}) por debajo de SMA 50 (${sma50:,.2f}).")

    if precio_val is not None and sma50 is not None:
        if precio_val > sma50:
            puntos_alcistas += 1
            senales.append("Precio actual cotizando sobre la media móvil de 50 períodos.")
        elif precio_val < sma50:
            puntos_bajistas += 1
            senales.append("Precio actual cotizando bajo la media móvil de 50 períodos.")

    # 3. MACD
    if macd is not None:
        if macd > 0:
            puntos_alcistas += 1
            senales.append(f"MACD positivo ({macd:,.4f}), indicando momentum alcista.")
        elif macd < 0:
            puntos_bajistas += 1
            senales.append(f"MACD negativo ({macd:,.4f}), indicando presión bajista.")

    # 4. Tendencia reportada por technical_analysis
    tend_low = tendencia.lower()
    if "alcista" in tend_low:
        puntos_alcistas += 1
        senales.append(f"Tendencia técnica identificada: {tendencia}.")
    elif "bajista" in tend_low:
        puntos_bajistas += 1
        senales.append(f"Tendencia técnica identificada: {tendencia}.")
    elif tendencia:
        senales.append(f"Tendencia técnica identificada: {tendencia}.")

    if not senales:
        senales.append("No se encontraron suficientes señales técnicas para el período consultado.")

    caida_fuerte = cambio_periodo_pct is not None and cambio_periodo_pct <= -15.0
    rebote_claro = cruce_alcista_confirmado and (rsi is not None and rsi < 38)

    # Clasificación final exigiendo confluencia y coherencia con el período
    if (not caida_fuerte or rebote_claro) and puntos_alcistas >= 3 and puntos_alcistas >= puntos_bajistas + 2:
        clasificacion = "Posible oportunidad alcista"
        color_estado = "#00E676"
        explicacion = (
            f"En el filtro '{periodo_etiqueta}', {nombre} reúne {puntos_alcistas} señales alcistas "
            f"frente a {puntos_bajistas} bajistas. Varios indicadores coinciden a favor del impulso "
            "alcista, pero sigue siendo una señal orientativa y no garantiza ganancias."
        )
    elif puntos_bajistas >= 3 and puntos_bajistas >= puntos_alcistas + 2:
        clasificacion = "Riesgo bajista"
        color_estado = "#FF5252"
        explicacion = (
            f"En el filtro '{periodo_etiqueta}', {nombre} acumula {puntos_bajistas} señales bajistas "
            f"frente a {puntos_alcistas} alcistas. Predominan indicadores de debilidad o presión "
            "vendedora en este horizonte temporal."
        )
    else:
        clasificacion = "Esperar"
        color_estado = "#FBBF24"
        cambio_txt = f"{cambio_periodo_pct:+.2f}%" if cambio_periodo_pct is not None else "N/D"
        explicacion = (
            f"En el filtro '{periodo_etiqueta}', {nombre} presenta {puntos_alcistas} señales alcistas "
            f"y {puntos_bajistas} bajistas (variación en el período: {cambio_txt}). "
            "Al no haber suficiente confirmación favorable, la clasificación prudente es Esperar."
        )

    return OportunidadActivo(
        nombre=nombre,
        simbolo=simbolo,
        tipo=tipo,
        periodo_etiqueta=periodo_etiqueta,
        precio_usd=precio_val,
        cambio_periodo_pct=cambio_periodo_pct,
        clasificacion=clasificacion,
        color_estado=color_estado,
        puntos_alcistas=puntos_alcistas,
        puntos_bajistas=puntos_bajistas,
        senales=senales,
        explicacion=explicacion,
        fecha_analisis=fecha_str,
    )


def detectar_oportunidades_mercado(
    analizar_fn: Callable[[str, str, str], dict],
    cryptos: Dict[str, str],
    stocks: Dict[str, str],
    periodo_etiqueta: str = "Mes",
    filtro_clasificacion: str = "Todos",
) -> List[OportunidadActivo]:
    periodo_clave = PERIODOS_OPORTUNIDAD.get(periodo_etiqueta, "mes")
    fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    activos = _resolver_activos_base(cryptos, stocks)
    resultados: List[OportunidadActivo] = []

    for nombre, simbolo, asset_id, tipo in activos:
        try:
            datos_tec = analizar_fn(asset_id, tipo, periodo_clave) or {}
        except Exception as exc:
            datos_tec = {
                "tendencia": f"Error al consultar ({exc})"
            }

        item = _evaluar_resultado_tecnico(
            nombre=nombre,
            simbolo=simbolo,
            tipo=tipo,
            periodo_etiqueta=periodo_etiqueta,
            resultado=datos_tec,
            fecha_str=fecha_str,
        )

        if filtro_clasificacion == "Todos" or item.clasificacion == filtro_clasificacion:
            resultados.append(item)

    return resultados