import requests
import pandas as pd
import yfinance as yf

from config import (
    COINGECKO_API_KEY,
    COINGECKO_BASE_URL,
    CRYPTOS,
    STOCKS
)


# Ventanas históricas disponibles en el filtro.
PERIODOS_DIAS = {
    "día": 1,
    "semana": 7,
    "mes": 30,
    "trimestre": 90,
    "semestre": 180,
    "año": 365
}


def get_crypto_history(crypto_id, days=365):
    """Descarga el historial de precios de CoinGecko."""
    if not COINGECKO_API_KEY:
        raise ValueError("Falta la API KEY de CoinGecko")

    url = f"{COINGECKO_BASE_URL}/coins/{crypto_id}/market_chart"
    params = {
        "vs_currency": "usd",
        "days": days
    }
    headers = {"x-cg-demo-api-key": COINGECKO_API_KEY}

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=30
    )
    response.raise_for_status()
    data = response.json()

    prices = data.get("prices", [])
    if not prices:
        raise ValueError(f"No hay historial disponible para {crypto_id}")

    df = pd.DataFrame(prices, columns=["fecha", "Close"])
    df["fecha"] = pd.to_datetime(df["fecha"], unit="ms", utc=True).dt.tz_convert(None)
    df.set_index("fecha", inplace=True)
    df["Close"] = pd.to_numeric(df["Close"], errors="coerce")
    df = df[["Close"]].dropna()
    return df.sort_index()


def get_stock_history(ticker, periodo="año"):
    """Descarga datos bursátiles con la granularidad apropiada."""
    configuracion = {
        "día": ("1d", "5m"),
        "semana": ("5d", "30m"),
        "mes": ("1mo", "1d"),
        "trimestre": ("3mo", "1d"),
        "semestre": ("6mo", "1d"),
        "año": ("1y", "1d")
    }
    period, interval = configuracion.get(periodo, ("1y", "1d"))

    historial = yf.Ticker(ticker).history(
        period=period,
        interval=interval,
        auto_adjust=True
    )

    if historial.empty:
        raise ValueError(f"No hay historial disponible para {ticker}")

    df = historial[["Close"]].copy()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df["Close"] = pd.to_numeric(df["Close"], errors="coerce")
    return df.dropna().sort_index()


def calculate_indicators(df):
    df = df.copy()

    df["SMA20"] = df["Close"].rolling(window=20, min_periods=20).mean()
    df["SMA50"] = df["Close"].rolling(window=50, min_periods=50).mean()

    df["EMA12"] = df["Close"].ewm(span=12, adjust=False).mean()
    df["EMA26"] = df["Close"].ewm(span=26, adjust=False).mean()

    df["MACD"] = df["EMA12"] - df["EMA26"]
    df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]

    delta = df["Close"].diff()
    ganancias = delta.clip(lower=0)
    perdidas = -delta.clip(upper=0)

    promedio_ganancias = ganancias.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()
    promedio_perdidas = perdidas.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = promedio_ganancias / promedio_perdidas
    df["RSI14"] = 100 - (100 / (1 + rs))

    # Evita NaN cuando no hubo pérdidas durante la ventana.
    df.loc[(promedio_perdidas == 0) & (promedio_ganancias > 0), "RSI14"] = 100
    df.loc[(promedio_perdidas == 0) & (promedio_ganancias == 0), "RSI14"] = 50

    return df


def identify_trend(df):
    validos = df.dropna(subset=["SMA20", "SMA50", "RSI14", "MACD", "MACD_Signal"])
    if validos.empty:
        return "Datos insuficientes"

    ultimo = validos.iloc[-1]
    if (
        ultimo["SMA20"] > ultimo["SMA50"]
        and ultimo["MACD"] > ultimo["MACD_Signal"]
        and 30 < ultimo["RSI14"] < 70
    ):
        return "Tendencia alcista"
    elif (
        ultimo["SMA20"] < ultimo["SMA50"]
        and ultimo["MACD"] < ultimo["MACD_Signal"]
    ):
        return "Tendencia bajista"
    return "Tendencia neutral"


def analyze_asset(asset, asset_type, periodo="año"):
    if periodo not in PERIODOS_DIAS:
        raise ValueError("Período no válido. Usa día, semana, mes, trimestre, semestre o año.")

    if asset_type == "Cripto":
        historial = get_crypto_history(asset, days=PERIODOS_DIAS[periodo])
    elif asset_type == "Acción":
        historial = get_stock_history(asset, periodo=periodo)
    else:
        raise ValueError("Tipo de activo no válido")

    if historial.empty:
        raise ValueError(f"No hay datos para analizar {asset}")

    indicadores = calculate_indicators(historial)
    ultimo = indicadores.iloc[-1]

    def valor_numerico(columna, decimales=2):
        valor = ultimo[columna]
        return round(float(valor), decimales) if pd.notna(valor) else None

    return {
        "activo": asset.upper(),
        "tipo": asset_type,
        "periodo": periodo,
        "precio_usd": valor_numerico("Close"),
        "rsi_14": valor_numerico("RSI14"),
        "macd": valor_numerico("MACD", 4),
        "sma_20": valor_numerico("SMA20"),
        "sma_50": valor_numerico("SMA50"),
        "tendencia": identify_trend(indicadores),
        "historial": indicadores
    }


def get_market_technical_analysis():
    resultados = []

    for crypto_id in CRYPTOS.values():
        try:
            resultados.append(analyze_asset(crypto_id, "Cripto", "año"))
        except Exception as error:
            print(f"Error analizando {crypto_id}: {error}")

    for ticker in STOCKS.values():
        try:
            resultados.append(analyze_asset(ticker, "Acción", "año"))
        except Exception as error:
            print(f"Error analizando {ticker}: {error}")

    return resultados


def get_analysis_summary():
    resultados = get_market_technical_analysis()
    if not resultados:
        return pd.DataFrame()

    resumen = []
    for resultado in resultados:
        fila = resultado.copy()
        fila.pop("historial", None)
        resumen.append(fila)

    return pd.DataFrame(resumen)
