from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional
from uuid import uuid4

import pandas as pd

from modules.opportunity_detector import PERIODOS_OPORTUNIDAD, detectar_oportunidades_mercado

RUTA_ALERTAS_JSON = Path("data/alertas_reglas.json")
RUTA_POSICIONES_JSON = Path("data/posiciones_activas.json")

CONDICIONES_DISPONIBLES = [
    "Precio mayor o igual a (USD)",
    "Precio menor o igual a (USD)",
    "RSI 14 menor o igual a",
    "RSI 14 mayor o igual a",
    "Cambio % en período mayor o igual a",
    "Cambio % en período menor o igual a",
    "Clasificación de oportunidad igual a",
]

CLASIFICACIONES_ALERTA = [
    "Posible oportunidad alcista",
    "Riesgo bajista",
    "Esperar",
]


@dataclass
class PosicionActivo:
    activo_etiqueta: str
    invirtiendo: bool = False
    precio_entrada: Optional[float] = None


@dataclass
class ReglaAlerta:
    id: str
    activo_etiqueta: str
    asset_id: str
    asset_type: str
    periodo_etiqueta: str
    condicion: str
    valor_objetivo: str
    activa: bool = True


@dataclass
class AlertaDisparada:
    regla_id: str
    activo_etiqueta: str
    periodo_etiqueta: str
    condicion: str
    valor_objetivo: str
    valor_actual_texto: str
    mensaje: str
    accion_sugerida: str
    estado_posicion_txt: str
    severidad: str  # "alcista" | "bajista" | "aviso"
    color_borde: str
    fecha_deteccion: str


def reglas_por_defecto(cryptos: Dict[str, str], stocks: Dict[str, str]) -> List[ReglaAlerta]:
    btc_id = next((v for v in cryptos.values() if str(v).lower() == "bitcoin"), "bitcoin")
    eth_id = next((v for v in cryptos.values() if str(v).lower() == "ethereum"), "ethereum")
    aapl_id = next((v for v in stocks.values() if str(v).upper() == "AAPL"), "AAPL")
    nvda_id = next((v for v in stocks.values() if str(v).upper() == "NVDA"), "NVDA")

    return [
        ReglaAlerta(
            id=str(uuid4())[:8],
            activo_etiqueta="Bitcoin (BTC)",
            asset_id=btc_id,
            asset_type="Cripto",
            periodo_etiqueta="Mes",
            condicion="RSI 14 menor o igual a",
            valor_objetivo="35",
            activa=True,
        ),
        ReglaAlerta(
            id=str(uuid4())[:8],
            activo_etiqueta="Apple (AAPL)",
            asset_id=aapl_id,
            asset_type="Acción",
            periodo_etiqueta="Trimestre",
            condicion="Clasificación de oportunidad igual a",
            valor_objetivo="Posible oportunidad alcista",
            activa=True,
        ),
        ReglaAlerta(
            id=str(uuid4())[:8],
            activo_etiqueta="NVIDIA (NVDA)",
            asset_id=nvda_id,
            asset_type="Acción",
            periodo_etiqueta="Trimestre",
            condicion="Clasificación de oportunidad igual a",
            valor_objetivo="Riesgo bajista",
            activa=True,
        ),
        ReglaAlerta(
            id=str(uuid4())[:8],
            activo_etiqueta="Ethereum (ETH)",
            asset_id=eth_id,
            asset_type="Cripto",
            periodo_etiqueta="Mes",
            condicion="Cambio % en período menor o igual a",
            valor_objetivo="-15",
            activa=True,
        ),
    ]


def posiciones_por_defecto(nombres_activos: List[str]) -> Dict[str, PosicionActivo]:
    return {
        nombre: PosicionActivo(activo_etiqueta=nombre, invirtiendo=False, precio_entrada=None)
        for nombre in nombres_activos
    }


def cargar_reglas(cryptos: Dict[str, str], stocks: Dict[str, str]) -> List[ReglaAlerta]:
    if RUTA_ALERTAS_JSON.exists():
        try:
            raw = json.loads(RUTA_ALERTAS_JSON.read_text(encoding="utf-8"))
            if isinstance(raw, list) and raw:
                return [ReglaAlerta(**item) for item in raw]
        except Exception:
            pass
    return reglas_por_defecto(cryptos, stocks)


def guardar_reglas(reglas: List[ReglaAlerta]) -> None:
    try:
        RUTA_ALERTAS_JSON.parent.mkdir(parents=True, exist_ok=True)
        RUTA_ALERTAS_JSON.write_text(
            json.dumps([asdict(r) for r in reglas], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def cargar_posiciones(nombres_activos: List[str]) -> Dict[str, PosicionActivo]:
    base = posiciones_por_defecto(nombres_activos)
    if RUTA_POSICIONES_JSON.exists():
        try:
            raw = json.loads(RUTA_POSICIONES_JSON.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for nombre, datos in raw.items():
                    if nombre in base and isinstance(datos, dict):
                        base[nombre] = PosicionActivo(
                            activo_etiqueta=nombre,
                            invirtiendo=bool(datos.get("invirtiendo", False)),
                            precio_entrada=datos.get("precio_entrada"),
                        )
        except Exception:
            pass
    return base


def guardar_posiciones(posiciones: Dict[str, PosicionActivo]) -> None:
    try:
        RUTA_POSICIONES_JSON.parent.mkdir(parents=True, exist_ok=True)
        RUTA_POSICIONES_JSON.write_text(
            json.dumps({k: asdict(v) for k, v in posiciones.items()}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


def _extraer_cambio_periodo(resultado: dict) -> Optional[float]:
    historial = resultado.get("historial")
    if isinstance(historial, pd.DataFrame) and not historial.empty and "Close" in historial.columns:
        closes = pd.to_numeric(historial["Close"], errors="coerce").dropna()
        if len(closes) >= 2 and float(closes.iloc[0]) != 0:
            return ((float(closes.iloc[-1]) - float(closes.iloc[0])) / float(closes.iloc[0])) * 100.0
    return None


def _construir_guia_inversion_venta(
    nombre: str,
    invirtiendo: bool,
    precio_entrada: Optional[float],
    precio_actual: Optional[float],
    rsi_val: Optional[float],
    clasificacion_actual: Optional[str],
    condicion: str,
    severidad: str,
) -> tuple[str, str]:
    """
    Devuelve (estado_posicion_txt, accion_sugerida) orientativa según si el usuario
    ya está invirtiendo o aún no tiene posición.
    """
    pnl_txt = ""
    if invirtiendo and precio_entrada and precio_entrada > 0 and precio_actual is not None:
        pnl_pct = ((precio_actual - precio_entrada) / precio_entrada) * 100.0
        pnl_txt = f" | Tu posición: {pnl_pct:+.2f}% (Entrada: ${precio_entrada:,.2f})"

    estado_txt = ("Ya estás invirtiendo" + pnl_txt) if invirtiendo else "Sin inversión activa"

    sobrecompra = rsi_val is not None and rsi_val >= 70
    sobreventa = rsi_val is not None and rsi_val <= 32
    es_alcista = (clasificacion_actual == "Posible oportunidad alcista") or (
        condicion in {"RSI 14 menor o igual a", "Cambio % en período mayor o igual a", "Precio mayor o igual a (USD)"}
        and severidad == "alcista"
    )
    es_bajista = (clasificacion_actual == "Riesgo bajista") or (
        condicion in {"RSI 14 mayor o igual a", "Cambio % en período menor o igual a", "Precio menor o igual a (USD)"}
        and severidad == "bajista"
    )

    if invirtiendo:
        if sobrecompra or es_bajista:
            accion = (
                f"Posible señal de VENTA / toma de ganancias o control de riesgo en {nombre}: "
                "los indicadores muestran debilidad o sobreextensión; evalúa asegurar utilidades o ajustar stop-loss."
            )
        elif es_alcista:
            accion = (
                f"Si ya estás invirtiendo en {nombre}: el impulso acompaña; puedes mantener posición con "
                "seguimiento de tendencia y gestión de riesgo (no hace falta comprar de inmediato si ya entraste)."
            )
        else:
            accion = (
                f"Si ya estás invirtiendo en {nombre}: escenario mixto o de pausa; evalúa mantener con cautela "
                "o reducir exposición si tu tolerancia al riesgo es baja."
            )
    else:
        if es_alcista or sobreventa:
            accion = (
                f"Posible momento para EVALUAR INVERTIR en {nombre}: las condiciones cumplen un escenario "
                "favorable o de rebote; confirma en el gráfico y define monto y stop-loss antes de entrar."
            )
        elif es_bajista or sobrecompra:
            accion = (
                f"Aún NO conviene apresurarte a invertir en {nombre}: se detecta presión bajista o sobrecompra; "
                "espera una mejor zona de entrada o confirmación de giro."
            )
        else:
            accion = (
                f"Mantente en observación para {nombre}: espera mayor confluencia de señales antes de invertir."
            )

    return estado_txt, accion


def evaluar_alertas(
    reglas: List[ReglaAlerta],
    analizar_fn: Callable[[str, str, str], dict],
    cryptos: Dict[str, str],
    stocks: Dict[str, str],
    posiciones: Optional[Dict[str, PosicionActivo]] = None,
) -> List[AlertaDisparada]:
    disparadas: List[AlertaDisparada] = []
    fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    posiciones = posiciones or {}

    cache_oportunidades: Dict[str, Dict[str, str]] = {}
    cache_tecnico: Dict[tuple[str, str, str], dict] = {}

    for regla in reglas:
        if not regla.activa:
            continue

        periodo_clave = PERIODOS_OPORTUNIDAD.get(regla.periodo_etiqueta, "mes")
        clave_tec = (regla.asset_id, regla.asset_type, periodo_clave)

        if clave_tec not in cache_tecnico:
            try:
                cache_tecnico[clave_tec] = analizar_fn(regla.asset_id, regla.asset_type, periodo_clave) or {}
            except Exception as exc:
                cache_tecnico[clave_tec] = {"error": str(exc)}

        datos = cache_tecnico[clave_tec]
        if "error" in datos:
            continue

        precio = datos.get("precio_usd")
        precio_val = float(precio) if precio is not None and pd.notna(precio) else None

        rsi = datos.get("rsi_14")
        rsi_val = float(rsi) if rsi is not None and pd.notna(rsi) else None

        cambio_pct = _extraer_cambio_periodo(datos)

        clasificacion_actual: Optional[str] = None
        if regla.condicion == "Clasificación de oportunidad igual a":
            if regla.periodo_etiqueta not in cache_oportunidades:
                ops = detectar_oportunidades_mercado(
                    analizar_fn=analizar_fn,
                    cryptos=cryptos,
                    stocks=stocks,
                    periodo_etiqueta=regla.periodo_etiqueta,
                    filtro_clasificacion="Todos",
                )
                mapa: Dict[str, str] = {}
                for op in ops:
                    mapa[op.nombre.lower()] = op.clasificacion
                    mapa[op.simbolo.lower()] = op.clasificacion
                cache_oportunidades[regla.periodo_etiqueta] = mapa

            mapa_ops = cache_oportunidades[regla.periodo_etiqueta]
            for clave_busqueda in [
                regla.activo_etiqueta.split("(")[0].strip().lower(),
                regla.asset_id.lower(),
            ]:
                if clave_busqueda in mapa_ops:
                    clasificacion_actual = mapa_ops[clave_busqueda]
                    break

        cumple = False
        valor_actual_txt = "No disponible"
        severidad = "aviso"
        color_borde = "#FBBF24"

        try:
            if regla.condicion == "Precio mayor o igual a (USD)":
                umbral = float(regla.valor_objetivo)
                if precio_val is not None:
                    valor_actual_txt = f"${precio_val:,.2f} USD"
                    cumple = precio_val >= umbral
                    severidad = "alcista"
                    color_borde = "#00E676"

            elif regla.condicion == "Precio menor o igual a (USD)":
                umbral = float(regla.valor_objetivo)
                if precio_val is not None:
                    valor_actual_txt = f"${precio_val:,.2f} USD"
                    cumple = precio_val <= umbral
                    severidad = "bajista"
                    color_borde = "#FF5252"

            elif regla.condicion == "RSI 14 menor o igual a":
                umbral = float(regla.valor_objetivo)
                if rsi_val is not None:
                    valor_actual_txt = f"RSI 14: {rsi_val:.1f}"
                    cumple = rsi_val <= umbral
                    severidad = "alcista"
                    color_borde = "#00E676"

            elif regla.condicion == "RSI 14 mayor o igual a":
                umbral = float(regla.valor_objetivo)
                if rsi_val is not None:
                    valor_actual_txt = f"RSI 14: {rsi_val:.1f}"
                    cumple = rsi_val >= umbral
                    severidad = "bajista"
                    color_borde = "#FF5252"

            elif regla.condicion == "Cambio % en período mayor o igual a":
                umbral = float(regla.valor_objetivo)
                if cambio_pct is not None:
                    valor_actual_txt = f"{cambio_pct:+.2f}%"
                    cumple = cambio_pct >= umbral
                    severidad = "alcista"
                    color_borde = "#00E676"

            elif regla.condicion == "Cambio % en período menor o igual a":
                umbral = float(regla.valor_objetivo)
                if cambio_pct is not None:
                    valor_actual_txt = f"{cambio_pct:+.2f}%"
                    cumple = cambio_pct <= umbral
                    severidad = "bajista"
                    color_borde = "#FF5252"

            elif regla.condicion == "Clasificación de oportunidad igual a":
                if clasificacion_actual is not None:
                    valor_actual_txt = clasificacion_actual
                    cumple = clasificacion_actual.strip().lower() == regla.valor_objetivo.strip().lower()
                    if "alcista" in clasificacion_actual.lower():
                        severidad = "alcista"
                        color_borde = "#00E676"
                    elif "bajista" in clasificacion_actual.lower():
                        severidad = "bajista"
                        color_borde = "#FF5252"
                    else:
                        severidad = "aviso"
                        color_borde = "#FBBF24"
        except ValueError:
            continue

        if cumple:
            pos = posiciones.get(regla.activo_etiqueta)
            invirtiendo = bool(pos.invirtiendo) if pos else False
            precio_entrada = pos.precio_entrada if pos else None

            estado_pos_txt, accion_txt = _construir_guia_inversion_venta(
                nombre=regla.activo_etiqueta,
                invirtiendo=invirtiendo,
                precio_entrada=precio_entrada,
                precio_actual=precio_val,
                rsi_val=rsi_val,
                clasificacion_actual=clasificacion_actual,
                condicion=regla.condicion,
                severidad=severidad,
            )

            disparadas.append(
                AlertaDisparada(
                    regla_id=regla.id,
                    activo_etiqueta=regla.activo_etiqueta,
                    periodo_etiqueta=regla.periodo_etiqueta,
                    condicion=regla.condicion,
                    valor_objetivo=regla.valor_objetivo,
                    valor_actual_texto=valor_actual_txt,
                    mensaje=(
                        f"{regla.activo_etiqueta} cumplió la condición '{regla.condicion} "
                        f"{regla.valor_objetivo}' en '{regla.periodo_etiqueta}' "
                        f"(Valor actual: {valor_actual_txt})."
                    ),
                    accion_sugerida=accion_txt,
                    estado_posicion_txt=estado_pos_txt,
                    severidad=severidad,
                    color_borde=color_borde,
                    fecha_deteccion=fecha_str,
                )
            )

    return disparadas