import requests
import pandas as pd
import yfinance as yf
from config import COINGECKO_API_KEY, COINGECKO_BASE_URL, CRYPTOS, STOCKS


def get_crypto_prices(crypto_ids=None, vs_currency="usd"):
    """Consulta precios actuales y cambio 24h en CoinGecko (plan Demo)."""
    if crypto_ids is None:
        crypto_ids = list(CRYPTOS.values())

    if not COINGECKO_API_KEY:
        raise ValueError("Falta COINGECKO_API_KEY en el archivo .env")

    url = f"{COINGECKO_BASE_URL}/simple/price"
    params = {
        "ids": ",".join(crypto_ids),
        "vs_currencies": vs_currency,
        "include_24hr_change": "true",
    }
    headers = {
        "x-cg-demo-api-key": COINGECKO_API_KEY,
    }

    response = requests.get(url, params=params, headers=headers, timeout=15)
    response.raise_for_status()
    data = response.json()

    rows = []
    for asset_id in crypto_ids:
        item = data.get(asset_id, {})
        rows.append({
            "activo": asset_id,
            "tipo": "Cripto",
            "precio_usd": item.get(vs_currency),
            "cambio_24h_pct": item.get(f"{vs_currency}_24h_change"),
        })

    return pd.DataFrame(rows)


def get_stock_prices(tickers=None):
    """Consulta el último precio de cierre y variación diaria de acciones con yfinance."""
    if tickers is None:
        tickers = list(STOCKS.values())

    rows = []
    for ticker in tickers:
        hist = yf.Ticker(ticker).history(period="5d")
        if hist.empty:
            rows.append({
                "activo": ticker,
                "tipo": "Acción",
                "precio_usd": None,
                "cambio_24h_pct": None,
            })
            continue

        closes = hist["Close"].dropna()
        last_price = float(closes.iloc[-1])
        prev_price = float(closes.iloc[-2]) if len(closes) > 1 else last_price
        change_pct = ((last_price - prev_price) / prev_price * 100) if prev_price else 0.0

        rows.append({
            "activo": ticker,
            "tipo": "Acción",
            "precio_usd": round(last_price, 2),
            "cambio_24h_pct": round(change_pct, 2),
        })

    return pd.DataFrame(rows)


def get_market_snapshot():
    """Combina criptomonedas y acciones en una sola tabla."""
    crypto_df = get_crypto_prices()
    stock_df = get_stock_prices()
    return pd.concat([crypto_df, stock_df], ignore_index=True)