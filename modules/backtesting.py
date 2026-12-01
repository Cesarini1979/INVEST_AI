from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from modules.opportunity_detector import PERIODOS_OPORTUNIDAD

MAPA_PERIODOS_BACKTEST: Dict[str, tuple[str, int]] = {
    "Día": ("día", 1),
    "día": ("día", 1),
    "Semana": ("semana", 7),
    "semana": ("semana", 7),
    "Mes": ("mes", 30),
    "mes": ("mes", 30),
    "Trimestre": ("trimestre", 90),
    "trimestre": ("trimestre", 90),
    "Semestre": ("semestre", 180),
    "semestre": ("semestre", 180),
    "Año": ("año", 365),
    "año": ("año", 365),
}


@dataclass
class ResultadoBacktest:
    activo_etiqueta: str
    periodo_etiqueta: str
    capital_inicial: float
    capital_final: float
    retorno_estrategia_pct: float
    retorno_buy_hold_pct: float
    max_drawdown_pct: float
    total_operaciones: int
    operaciones_ganadoras: int
    win_rate_pct: float
    curva_capital: pd.DataFrame
    registro_operaciones: pd.DataFrame
    resumen_texto: str


def _recortar_historial_periodo(historial: pd.DataFrame, dias: int) -> pd.DataFrame:
    df = historial.copy()
    if isinstance(df.index, pd.DatetimeIndex):
        df = df.sort_index()
        if not df.empty:
            fecha_max = df.index.max()
            limite = fecha_max - pd.Timedelta(days=dias)
            recorte = df[df.index >= limite]
            if len(recorte) >= 2:
                return recorte
    return df.tail(max(2, min(len(df), dias)))


def _clasificar_fila_historica(
    close_prev: float,
    close_act: float,
    rsi_act: Optional[float],
    sma20_act: Optional[float],
    sma50_act: Optional[float],
    macd_act: Optional[float],
    macd_sig_act: Optional[float],
    cambio_acum_pct: float,
) -> str:
    alcistas = 0
    bajistas = 0

    if rsi_act is not None:
        if rsi_act < 32:
            alcistas += 1
        elif rsi_act > 70:
            bajistas += 1

    if sma20_act is not None and sma50_act is not None:
        if sma20_act > sma50_act:
            alcistas += 1
        elif sma20_act < sma50_act:
            bajistas += 1

    if sma50_act is not None:
        if close_act > sma50_act:
            alcistas += 1
        elif close_act < sma50_act:
            bajistas += 1

    if macd_act is not None:
        if macd_act > 0:
            alcistas += 1
        elif macd_act < 0:
            bajistas += 1
        if macd_sig_act is not None:
            if macd_act > macd_sig_act:
                alcistas += 1
            elif macd_act < macd_sig_act:
                bajistas += 1

    if close_act > close_prev:
        alcistas += 1
    elif close_act < close_prev:
        bajistas += 1

    caida_fuerte = cambio_acum_pct <= -15.0

    if not caida_fuerte and alcistas >= 3 and alcistas >= bajistas + 2:
        return "Posible oportunidad alcista"
    if bajistas >= 3 and bajistas >= alcistas + 2:
        return "Riesgo bajista"
    return "Esperar"


def ejecutar_simulacion_historica(
    analizar_fn: Callable[[str, str, str], dict],
    asset_id: str,
    asset_type: str,
    activo_etiqueta: str,
    periodo_etiqueta: str = "Año",
    capital_inicial: float = 1000.0,
    comision_pct: float = 0.1,
) -> ResultadoBacktest:
    periodo_clave, dias_ventana = MAPA_PERIODOS_BACKTEST.get(
        periodo_etiqueta,
        (PERIODOS_OPORTUNIDAD.get(periodo_etiqueta, "año"), 365),
    )
    etiqueta_limpia = periodo_etiqueta.capitalize() if periodo_etiqueta.islower() else periodo_etiqueta

    datos = analizar_fn(asset_id, asset_type, periodo_clave) or {}
    historial_raw = datos.get("historial")

    curva_vacia = pd.DataFrame(columns=["Estrategia INVEST AI (USD)", "Buy & Hold (USD)"])
    ops_vacia = pd.DataFrame(columns=["Fecha", "Acción", "Precio USD", "Resultado %", "Motivo"])

    if not isinstance(historial_raw, pd.DataFrame) or historial_raw.empty or "Close" not in historial_raw.columns:
        return ResultadoBacktest(
            activo_etiqueta=activo_etiqueta,
            periodo_etiqueta=etiqueta_limpia,
            capital_inicial=capital_inicial,
            capital_final=capital_inicial,
            retorno_estrategia_pct=0.0,
            retorno_buy_hold_pct=0.0,
            max_drawdown_pct=0.0,
            total_operaciones=0,
            operaciones_ganadoras=0,
            win_rate_pct=0.0,
            curva_capital=curva_vacia,
            registro_operaciones=ops_vacia,
            resumen_texto=f"No hay historial suficiente para ejecutar la simulación en el período '{etiqueta_limpia}'.",
        )

    df = _recortar_historial_periodo(historial_raw, dias_ventana)
    closes = pd.to_numeric(df["Close"], errors="coerce")
    df = df[closes.notna()].copy()
    closes = closes.loc[df.index].astype(float)

    if len(closes) < 2:
        return ResultadoBacktest(
            activo_etiqueta=activo_etiqueta,
            periodo_etiqueta=etiqueta_limpia,
            capital_inicial=capital_inicial,
            capital_final=capital_inicial,
            retorno_estrategia_pct=0.0,
            retorno_buy_hold_pct=0.0,
            max_drawdown_pct=0.0,
            total_operaciones=0,
            operaciones_ganadoras=0,
            win_rate_pct=0.0,
            curva_capital=curva_vacia,
            registro_operaciones=ops_vacia,
            resumen_texto=f"Se requieren al menos 2 registros históricos en '{etiqueta_limpia}' para simular.",
        )

    rsi_s = pd.to_numeric(df["RSI14"], errors="coerce") if "RSI14" in df.columns else pd.Series(np.nan, index=df.index)
    sma20_s = pd.to_numeric(df["SMA20"], errors="coerce") if "SMA20" in df.columns else pd.Series(np.nan, index=df.index)
    sma50_s = pd.to_numeric(df["SMA50"], errors="coerce") if "SMA50" in df.columns else pd.Series(np.nan, index=df.index)
    macd_s = pd.to_numeric(df["MACD"], errors="coerce") if "MACD" in df.columns else pd.Series(np.nan, index=df.index)
    msig_s = pd.to_numeric(df["MACD_Signal"], errors="coerce") if "MACD_Signal" in df.columns else pd.Series(np.nan, index=df.index)

    efectivo = float(capital_inicial)
    unidades = 0.0
    en_posicion = False
    precio_entrada = 0.0
    comision = max(0.0, float(comision_pct)) / 100.0

    precio_inicial = float(closes.iloc[0])
    unidades_bh = capital_inicial / precio_inicial if precio_inicial > 0 else 0.0

    valores_estrategia: List[float] = [efectivo]
    valores_bh: List[float] = [unidades_bh * precio_inicial]
    fechas_curva: List = [df.index[0]]
    operaciones: List[Dict[str, object]] = []
    trades_cerrados: List[float] = []

    for i in range(1, len(closes)):
        idx_actual = df.index[i]
        c_prev = float(closes.iloc[i - 1])
        c_act = float(closes.iloc[i])
        cambio_acum = ((c_act - precio_inicial) / precio_inicial * 100.0) if precio_inicial > 0 else 0.0

        rsi_v = float(rsi_s.iloc[i]) if pd.notna(rsi_s.iloc[i]) else None
        s20_v = float(sma20_s.iloc[i]) if pd.notna(sma20_s.iloc[i]) else None
        s50_v = float(sma50_s.iloc[i]) if pd.notna(sma50_s.iloc[i]) else None
        macd_v = float(macd_s.iloc[i]) if pd.notna(macd_s.iloc[i]) else None
        msig_v = float(msig_s.iloc[i]) if pd.notna(msig_s.iloc[i]) else None

        senal = _clasificar_fila_historica(
            close_prev=c_prev,
            close_act=c_act,
            rsi_act=rsi_v,
            sma20_act=s20_v,
            sma50_act=s50_v,
            macd_act=macd_v,
            macd_sig_act=msig_v,
            cambio_acum_pct=cambio_acum,
        )

        if not en_posicion and senal == "Posible oportunidad alcista" and efectivo > 0 and c_act > 0:
            costo_total = efectivo * (1.0 - comision)
            unidades = costo_total / c_act
            efectivo = 0.0
            en_posicion = True
            precio_entrada = c_act
            operaciones.append({
                "Fecha": str(idx_actual)[:19],
                "Acción": "COMPRA (Simulada)",
                "Precio USD": round(c_act, 2),
                "Resultado %": "-",
                "Motivo": senal,
            })

        elif en_posicion and (senal == "Riesgo bajista" or (rsi_v is not None and rsi_v >= 75.0)):
            ingreso_neto = (unidades * c_act) * (1.0 - comision)
            pnl_trade_pct = ((c_act - precio_entrada) / precio_entrada * 100.0) if precio_entrada > 0 else 0.0
            trades_cerrados.append(pnl_trade_pct)
            efectivo = ingreso_neto
            unidades = 0.0
            en_posicion = False
            motivo_salida = "Riesgo bajista" if senal == "Riesgo bajista" else f"RSI extremo ({rsi_v:.1f})"
            operaciones.append({
                "Fecha": str(idx_actual)[:19],
                "Acción": "VENTA (Simulada)",
                "Precio USD": round(c_act, 2),
                "Resultado %": f"{pnl_trade_pct:+.2f}%",
                "Motivo": motivo_salida,
            })

        valor_actual_est = efectivo + (unidades * c_act if en_posicion else 0.0)
        valores_estrategia.append(valor_actual_est)
        valores_bh.append(unidades_bh * c_act)
        fechas_curva.append(idx_actual)

    capital_final = float(valores_estrategia[-1])
    retorno_est_pct = ((capital_final - capital_inicial) / capital_inicial * 100.0) if capital_inicial > 0 else 0.0
    retorno_bh_pct = ((valores_bh[-1] - capital_inicial) / capital_inicial * 100.0) if capital_inicial > 0 else 0.0

    curva_arr = np.array(valores_estrategia, dtype=float)
    picos_max = np.maximum.accumulate(curva_arr)
    drawdowns = np.where(picos_max > 0, (curva_arr - picos_max) / picos_max * 100.0, 0.0)
    max_dd_pct = float(np.min(drawdowns)) if len(drawdowns) > 0 else 0.0

    total_ops = len(trades_cerrados)
    ganadoras = sum(1 for r in trades_cerrados if r > 0)
    win_rate = (ganadoras / total_ops * 100.0) if total_ops > 0 else 0.0

    curva_df = pd.DataFrame(
        {
            "Estrategia INVEST AI (USD)": valores_estrategia,
            "Buy & Hold (USD)": valores_bh,
        },
        index=pd.Index(fechas_curva, name="Fecha"),
    )

    ops_df = (
        pd.DataFrame(operaciones)
        if operaciones
        else pd.DataFrame(columns=["Fecha", "Acción", "Precio USD", "Resultado %", "Motivo"])
    )

    if retorno_est_pct > retorno_bh_pct:
        comparacion = "superó a Buy & Hold"
    elif retorno_est_pct < retorno_bh_pct:
        comparacion = "quedó por debajo de Buy & Hold"
    else:
        comparacion = "empató con Buy & Hold"

    resumen = (
        f"En '{etiqueta_limpia}', simular con ${capital_inicial:,.2f} USD en {activo_etiqueta} "
        f"terminó en ${capital_final:,.2f} USD ({retorno_est_pct:+.2f}%), lo cual {comparacion} "
        f"({retorno_bh_pct:+.2f}%). Caída máxima (Drawdown): {max_dd_pct:.2f}%."
    )

    return ResultadoBacktest(
        activo_etiqueta=activo_etiqueta,
        periodo_etiqueta=etiqueta_limpia,
        capital_inicial=capital_inicial,
        capital_final=capital_final,
        retorno_estrategia_pct=retorno_est_pct,
        retorno_buy_hold_pct=retorno_bh_pct,
        max_drawdown_pct=max_dd_pct,
        total_operaciones=total_ops,
        operaciones_ganadoras=ganadoras,
        win_rate_pct=win_rate,
        curva_capital=curva_df,
        registro_operaciones=ops_df,
        resumen_texto=resumen,
    )