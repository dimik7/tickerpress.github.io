from main import CURATED_TICKERS, generate_financial_analysis, save_analysis

for ticker in CURATED_TICKERS:
    result = generate_financial_analysis(ticker)
    save_analysis(ticker, result["summary"], result["full"], result["verdict"])
    print(f"Saved {ticker}")
    