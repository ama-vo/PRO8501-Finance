import financedatabase as fd


SECURITY_TYPE_BASE = {
    'SS': fd.Equities().select(only_primary_listing=True, exclude_delisted=True),
    'ETF': fd.ETFs().select(only_primary_listing=True, exclude_delisted=True),
}



def search_tickers(security_type, search):

    
    search = search.strip().lower()

    symbols = SECURITY_TYPE_BASE[security_type].index.str.lower()
    names = SECURITY_TYPE_BASE[security_type]["name"].str.lower()

    tickers = SECURITY_TYPE_BASE[security_type][symbols.str.startswith(search) | names.str.contains(search, regex=False)]

    return tickers.head(10).reset_index().to_dict("records")