import pandas as pd
import requests
import streamlit as st
import yfinance as yf
from config import COINGECKO_BASE_URL, COINGECKO_API_KEY, CRYPTOS, STOCKS

CRYPTO_COLUMNS = ["activo", "tipo", "precio_usd", "cambio_24h_pct"]


def _empty_crypto_df(crypto_ids, vs_currency="usd"):
  return pd.DataFrame([
      {
          "activo": asset_id,
          "tipo": "Cripto",
          "precio_usd": None,
          "cambio_24h_pct": None,
      }
      for asset_id in crypto_ids
  ])


def get_crypto_prices(crypto_ids=None, vs_currency="usd"):
  """Consulta precios actuales y cambio 24h en CoinGecko (plan Demo)."""
  if crypto_ids is None:
    crypto_ids = list(CRYPTOS.values())

  if not COINGECKO_API_KEY:
    st.warning(
        "No se configuró COINGECKO_API_KEY; se omiten los precios de"
        " criptomonedas por ahora."
    )
    return _empty_crypto_df(crypto_ids, vs_currency)

  url = f"{COINGECKO_BASE_URL}/simple/price"
  params = {
      "ids": ",".join(crypto_ids),
      "vs_currencies": vs_currency,
      "include_24hr_change": "true",
  }
  headers = {
      "x-cg-demo-api-key": COINGECKO_API_KEY,
  }

  try:
    response = requests.get(url, params=params, headers=headers, timeout=15)
    response.raise_for_status()
    data = response.json()
  except Exception as exc:
    st.warning(f"No fue posible consultar CoinGecko: {exc}")
    return _empty_crypto_df(crypto_ids, vs_currency)

  rows = []
  for asset_id in crypto_ids:
    item = data.get(asset_id, {})
    rows.append({
        "activo": asset_id,
        "tipo": "Cripto",
        "precio_usd": item.get(vs_currency),
        "cambio_24h_pct": item.get(f"{vs_currency}_24h_change"),
    })

  return pd.DataFrame(rows, columns=CRYPTO_COLUMNS)


def get_stock_prices(tickers=None):
  """Consulta el último precio de cierre y variación diaria de acciones con yfinance."""
  if tickers is None:
    tickers = list(STOCKS.values())

  rows = []
  for ticker in tickers:
    try:
      hist = yf.Ticker(ticker).history(period="5d")
    except Exception:
      hist = pd.DataFrame()

    if hist.empty:
      rows.append({
          "activo": ticker,
          "tipo": "Acción",
          "precio_usd": None,
          "cambio_24h_pct": None,
      })
      continue

    closes = hist["Close"].dropna()
    if closes.empty:
      rows.append({
          "activo": ticker,
          "tipo": "Acción",
          "precio_usd": None,
          "cambio_24h_pct": None,
      })
      continue

    last_price = float(closes.iloc[-1])
    prev_price = float(closes.iloc[-2]) if len(closes) > 1 else last_price
    change_pct = (
        ((last_price - prev_price) / prev_price * 100) if prev_price else 0.0
    )

    rows.append({
        "activo": ticker,
        "tipo": "Acción",
        "precio_usd": round(last_price, 2),
        "cambio_24h_pct": round(change_pct, 2),
    })

  return pd.DataFrame(rows, columns=CRYPTO_COLUMNS)


def get_market_snapshot():
  """Combina criptomonedas y acciones en una sola tabla."""
  crypto_df = get_crypto_prices()
  stock_df = get_stock_prices()
  return pd.concat([crypto_df, stock_df], ignore_index=True)