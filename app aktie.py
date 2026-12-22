import math
import time
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Aktie- & ETF-analysatorn", page_icon="📈", layout="wide"
)


@st.cache_data(ttl=300)
def hamta_aktiedata(ticker_symbol):
  """Hämtar historik och info (cachas i 5 min för att undvika Yahoo-blockering)."""
  for i in range(2):
    try:
      aktie = yf.Ticker(ticker_symbol)
      hist = aktie.history(period="5y")

      info = {}
      try:
        info = aktie.info or {}
      except Exception:
        info = {}

      # Om historik saknas helt, testa fast_info som backup
      if hist is None or hist.empty:
        return None, None, None, "Ingen prishistorik hittades."

      return aktie, info, hist, None
    except Exception as e:
      if i == 0:
        time.sleep(1)
        continue
      return None, None, None, str(e)


def berakna_score(pris, ma50, ma200, utv_1y, tillvaxt, pe_tal):
  score = 50
  if ma50 and pris and pris > ma50:
    score += 10
  elif ma50:
    score -= 10
  if ma200 and pris and pris > ma200:
    score += 10
  elif ma200:
    score -= 10
  if utv_1y is not None:
    if utv_1y > 20:
      score += 10
    elif utv_1y > 0:
      score += 5
    elif utv_1y < -15:
      score -= 10
    else:
      score -= 5
  if tillvaxt is not None and not math.isnan(tillvaxt):
    t_proc = tillvaxt * 100
    if t_proc > 15:
      score += 10
    elif t_proc > 0:
      score += 5
    else:
      score -= 10
  if pe_tal and not math.isnan(pe_tal):
    if 0 < pe_tal < 25:
      score += 10
    elif pe_tal > 50:
      score -= 5
  return max(1, min(100, int(score)))


st.title("📈 Aktie- & ETF-analysatorn")
st.caption(
    "OBS: Endast utbildningsdata och historik – inte finansiell rådgivning."
)

tab1, tab2, tab3 = st.tabs(
    ["🔍 Aktieanalys", "🔥 Trend Detector", "🚀 Framtida trender"]
)

# --- FLIK 1: AKTIEANALYS ---
with tab1:
  ticker = (
      st.text_input(
          "Skriv en ticker (t.ex. AAPL, META, INTC, INVE-B.ST):", value="AAPL"
      )
      .strip()
      .upper()
  )
  if st.button("Analysera", type="primary") and ticker:
    with st.spinner(f"Hämtar data för {ticker}..."):
      aktie, info, hist, fel = hamta_aktiedata(ticker)

    if fel or hist is None or hist.empty:
      st.warning(
          f"Kunde inte hitta **{ticker}**. Kontrollera stavningen (svenska"
          " aktier slutar på `.ST`, t.ex. `INVE-B.ST`)."
      )
    else:
      # Hämta pris från historiken först (fungerar även om aktie.info blockeras!)
      slutpris = float(hist["Close"].iloc[-1])
      pris = (
          info.get("currentPrice")
          or info.get("regularMarketPrice")
          or slutpris
      )
      namn = info.get("longName") or info.get("shortName") or ticker
      sektor = info.get("sector", "Okänd / ETF eller Fond")
      valuta = info.get("currency", "USD")
      hogst_52v = info.get("fiftyTwoWeekHigh") or float(
          hist["High"].tail(252).max()
      )
      lagst_52v = info.get("fiftyTwoWeekLow") or float(
          hist["Low"].tail(252).min()
      )
      pe_tal = info.get("trailingPE")
      tillvaxt = info.get("revenueGrowth")
      utdelning = info.get("dividendYield")

      utv_idag = utv_1v = utv_1y = utv_5y = cagr_5y = None
      ma50 = ma200 = None

      if len(hist) > 1:
        utv_idag = (
            (slutpris - float(hist["Close"].iloc[-2]))
            / float(hist["Close"].iloc[-2])
        ) * 100
      if len(hist) > 5:
        utv_1v = (
            (slutpris - float(hist["Close"].iloc[-6]))
            / float(hist["Close"].iloc[-6])
        ) * 100
      if len(hist) > 252:
        utv_1y = (
            (slutpris - float(hist["Close"].iloc[-253]))
            / float(hist["Close"].iloc[-253])
        ) * 100
      if len(hist) > 20:
        start_5y = float(hist["Close"].iloc[0])
        utv_5y = ((slutpris - start_5y) / start_5y) * 100
        ar_antal = len(hist) / 252
        if ar_antal >= 1.0 and start_5y > 0:
          cagr_5y = (((slutpris / start_5y) ** (1 / ar_antal)) - 1) * 100
      if len(hist) >= 50:
        ma50 = float(hist["Close"].rolling(50).mean().iloc[-1])
      if len(hist) >= 200:
        ma200 = float(hist["Close"].rolling(200).mean().iloc[-1])

      score = berakna_score(pris, ma50, ma200, utv_1y, tillvaxt, pe_tal)

      st.subheader(f"{namn} ({ticker})")
      st.write(f"**Sektor:** {sektor}")

      col1, col2, col3, col4 = st.columns(4)
      col1.metric(
          "Pris",
          f"{pris:.2f} {valuta}",
          f"{utv_idag:+.2f}% idag" if utv_idag is not None else None,
      )
      col2.metric("Data Score", f"{score} / 100")
      col3.metric("P/E-tal", f"{pe_tal:.1f}" if pe_tal else "Saknas")
      if utdelning and not math.isnan(utdelning):
        utd_proc = utdelning if utdelning > 0.1 else utdelning * 100
        col4.metric("Direktavkastning", f"{utd_proc:.2f}%")
      else:
        col4.metric("Direktavkastning", "Ingen / okänd")

      st.line_chart(hist["Close"], use_container_width=True)

      st.markdown("### Historisk utveckling")
      c1, c2, c3, c4 = st.columns(4)
      c1.write(
          f"**1 vecka:** {utv_1v:+.2f}%"
          if utv_1v is not None
          else "**1 vecka:** Saknas"
      )
      c2.write(
          f"**1 år:** {utv_1y:+.2f}%"
          if utv_1y is not None
          else "**1 år:** Saknas"
      )
      c3.write(
          f"**Hela perioden (upp till 5 år):** {utv_5y:+.2f}%"
          if utv_5y is not None
          else "**5 år:** Saknas"
      )
      if cagr_5y is not None:
        c4.write(f"**Snitt/år (CAGR):** {cagr_5y:+.2f}%")
      else:
        c4.write("**Snitt/år:** Kräver minst 1 års historik")

      if hogst_52v and lagst_52v:
        st.write(
            f"**52-veckors intervall:** {lagst_52v:.2f} – {hogst_52v:.2f}"
            f" {valuta}"
        )
      if tillvaxt is not None and not math.isnan(tillvaxt):
        st.write(f"**Omsättningstillväxt:** {tillvaxt * 100:+.1f}%")

      st.markdown("### Största fonder & institutioner/ETF:er")
      try:
        fonder = aktie.mutualfund_holders
        if fonder is not None and not fonder.empty:
          for _, rad in fonder.head(5).iterrows():
            andel = rad.get("pctHeld", 0)
            if andel is None or (isinstance(andel, float) and math.isnan(andel)):
              continue
            andel_proc = andel * 100 if andel < 1 else andel
            if andel_proc > 0:
              st.write(f"• {rad.get('Holder', 'Okänd')}: {andel_proc:.3f}%")
            else:
              st.write(f"• {rad.get('Holder', 'Okänd')}: <0.001%")
        else:
          st.write("Fonddata saknas för denna aktie.")
      except Exception:
        st.write("Kunde inte hämta fonddata just nu.")

# --- FLIK 2: TREND DETECTOR ---
with tab2:
  st.subheader("Trend Detector: Idag, 1 månad, 1 år & 5 år")
  if st.button("Kör Trend Detector"):
    teman = {
        "Cybersäkerhet (CIBR)": "CIBR",
        "Rymd & Försvar (ITA)": "ITA",
        "AI & Tech (XLK)": "XLK",
        "Halvledare / Chips (SMH)": "SMH",
        "Energi & Elnät (XLE)": "XLE",
        "Hälsa & Bioteknik (XLV)": "XLV",
        "Hela USA-marknaden (SPY)": "SPY",
    }
    rader = []
    with st.spinner("Hämtar marknadsdata..."):
      for namn, t in teman.items():
        try:
          h = yf.Ticker(t).history(period="5y")
          if len(h) > 25:
            p_nu = float(h["Close"].iloc[-1])
            p_igar = float(h["Close"].iloc[-2])
            p_1m = (
                float(h["Close"].iloc[-22])
                if len(h) > 22
                else float(h["Close"].iloc[0])
            )
            p_1y = (
                float(h["Close"].iloc[-253])
                if len(h) > 252
                else float(h["Close"].iloc[0])
            )
            p_5y = float(h["Close"].iloc[0])
            rader.append({
                "Sektor / Tema": namn,
                "Idag (%)": round(((p_nu - p_igar) / p_igar) * 100, 2),
                "1 månad (%)": round(((p_nu - p_1m) / p_1m) * 100, 2),
                "1 år (%)": round(((p_nu - p_1y) / p_1y) * 100, 2),
                "5 år (%)": round(((p_nu - p_5y) / p_5y) * 100, 2),
            })
        except Exception:
          continue
    if rader:
      rader.sort(key=lambda x: x["1 månad (%)"], reverse=True)
      st.dataframe(rader, use_container_width=True)
    else:
      st.error("Kunde inte hämta trenddata just nu.")

# --- FLIK 3: FRAMTIDA TRENDER ---
with tab3:
  st.subheader("Framtida trender (2027–2030)")
  st.markdown("""
* **1. AI-applikationer, Robotik & Cybersäkerhet** *(BlackRock & Goldman Sachs 2027 Outlooks)*
  Fokus breddas från att bara bygga AI-datacenter till företag som använder AI i praktiken, robotik och cybersäkerhet. Exempel: `CIBR`, `BOTZ`.
* **2. Energi, Elnät & Kraftinfrastruktur** *(McKinsey & BlackRock)*
  Datacenter kräver enorma mängder el, vilket driver investeringar i elnät, kraftproduktion och förnybar energi. Exempel: `XLE`, `GRID`.
* **3. Rymd, Satelliter & Försvar** *(Morningstar)*
  Fortsatt stora investeringar i raket- och satellitnätverk för global uppkoppling och försvar. Exempel: `ITA`, `UFO`.
* **4. Halvledare & Skräddarsydda AI-chip** *(Bloomberg Intelligence)*
  Ökat behov av specialbyggda AI-chip (ASICs) utöver traditionella GPU:er. Exempel: `SMH`.
""")
