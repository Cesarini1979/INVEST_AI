
import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# Obtener la clave desde el entorno local o Streamlit Cloud
try:
    COINGECKO_API_KEY = st.secrets.get(
        "COINGECKO_API_KEY",
        os.getenv("COINGECKO_API_KEY", "")
    ).strip()
except Exception:
    COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "").strip()

COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"

CRYPTOS = {
    "Bitcoin": "bitcoin",
    "Ethereum": "ethereum",
}

STOCKS = {
    "Apple": "AAPL",
    "NVIDIA": "NVDA",
}
