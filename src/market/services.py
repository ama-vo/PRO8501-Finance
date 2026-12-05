import yfinance as yf

PERIODS = {
    "7d": "1m",
    "1mo": "1d",
    "6mo": "1d",
    "1y": "1d",
    "5y": "1wk",
}

# We associate a perdiod to an interval of recuperation of data
# The periods are accessibles in the yfinance documentation 

INTRADAY = {"1m"}

def get_history(symbol, period="1y"):
    if period not in PERIODS:
        raise ValueError(f"Période inconnue : {period}")

    symbol = symbol.upper().strip()
    interval = PERIODS[period]
    ticker = yf.Ticker(symbol)

    df = ticker.history(
        period=period,
        interval=interval
    )
    if df.empty:
        return None

    df = df.dropna(subset=["Close"])

<<<<<<< Updated upstream
    # Avec un point par heure, il faut afficher l'heure en plus de la date
=======
    if df.empty:
        return None

    # With one point by hour, we have to show the hour and the date 
>>>>>>> Stashed changes
    date_format = "%d/%m %H:%M" if interval in INTRADAY else "%Y-%m-%d"

    data = {
        "symbol": symbol,
        "labels": df.index.strftime(date_format).tolist(),
        "values": df["Close"].round(2).tolist()
    }

    # We transform the data that we got on yfinance in dictionnary
    
    return data
