


# %%q
from vnstock import Listing
listing = Listing()
#%%q
INDUSTRY_EN = {
    3: "Real Estate",
    24: "Construction",
    23: "Transport & Warehousing",
    18: "Plastics & Chemicals",
    22: "Utilities",
    1: "Wholesale",
    21: "Building Materials",
    5: "Securities",
    19: "Food & Beverage",
    6: "Technology & IT",
    10: "Mining",
    26: "Support Manufacturing",
    11: "Banking",
    16: "Household Goods",
    8: "Healthcare",
    27: "Electrical Equipment",
    7: "Retail",
    20: "Seafood Processing",
    12: "Agriculture & Forestry",
    2: "Insurance",
    15: "Machinery & Equipment",
    25: "Hospitality & Leisure",
    28: "Consulting & Support Services",
    17: "Rubber Products",
    29: "Other Financials",
}

_industry_cache = None
def get_industry_map():
    global _industry_cache
    if _industry_cache is None:
        from vnstock import Listing
        df = Listing().symbols_by_industries()
        _industry_cache = dict(zip(df['symbol'], df['industry_code']))
    return _industry_cache

# %%q
import pandas as pd
from vnstock import Finance, Reference

finance = Finance(source="vci", symbol="VCB", period="year")
balance_sheet = finance.balance_sheet()
income_statement = finance.income_statement()
cash_flow = finance.cash_flow()

statements = {
    "Balance Sheet": balance_sheet,
    "Income Statement": income_statement,
    "Cash Flow": cash_flow
}

for name, df in statements.items():
    print(f"\n{'='*50}")
    print(name)
    print('='*50)
    for _, row in df.iterrows():
        item_vi = row.get('item', '')
        item_en = row.get('item_en', '')
        print(f"VI: {item_vi}  |  EN: {item_en}")

# %%q
# setting up API
from dotenv import load_dotenv
from matplotlib import ticker
load_dotenv()  # add this near your other imports, before anything uses os.getenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
app = FastAPI()
# Allows your HTML file (opened directly in browser) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # fine for local testing; tighten later
    allow_methods=["*"],
    allow_headers=["*"],
)
# %%q
CURATED_TICKER=['ACB', 'BID', 'BSR', 'CTG', 'FPT', 'GAS', 'GVR', 'HDB', 'HPG', 'LPB', 'MBB', 'MSN', 'MWG', 'PLX', 'SAB', 'SHB', 'SSB', 'SSI', 'STB', 'TCB', 'TPB', 'VCB', 'VHM', 'VIB', 'VIC', 'VJC', 'VNM', 'VPB', 'VPL', 'VRE']

@app.get("/api/valid-tickers")
def get_valid_tickers():
    return {"tickers": CURATED_TICKER}


@app.get("/api/company/{ticker}")
def get_company(ticker: str):
    conn = sqlite3.connect('stocks.db')
    cursor = conn.execute(
        "SELECT narrative_text, generated_at FROM analysis_cache WHERE ticker = ? ORDER BY generated_at DESC LIMIT 1",
        (ticker,)
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"ticker": ticker, "narrative": row[0], "generated_at": row[1]}
    return {"error": "not found"}
    
    #calling VCB datas

from vnstock.api.quote import Quote
from datetime import datetime, timedelta
import json

@app.get("/api/company/{ticker}/prices")
def get_prices(ticker: str):
    conn = sqlite3.connect('stocks.db')
    cursor = conn.execute(
        "SELECT data_json, period FROM financial_statements WHERE ticker = ? AND statement_type = 'prices' ORDER BY id DESC LIMIT 1",
        (ticker,)
    )
    row = cursor.fetchone()

    if row:
        cached_at = datetime.fromisoformat(row[1])
        if datetime.now() - cached_at < timedelta(days=1):
            conn.close()
            return json.loads(row[0])

    q = Quote(symbol=ticker, source='VCI')
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
    df = q.history(start=start_date, end=end_date, interval='D')
    df['time'] = df['time'].astype(str)
    result = df[['time', 'close', 'volume']].to_dict(orient='records')

    conn.execute(
        "INSERT INTO financial_statements (ticker, period, statement_type, data_json) VALUES (?, ?, ?, ?)",
        (ticker, datetime.now().isoformat(), "prices", json.dumps(result))
    )
    conn.commit()
    conn.close()
    return result


@app.get("/api/company/{ticker}/info")
def get_company_info(ticker: str):
    conn = sqlite3.connect('stocks.db')
    cursor = conn.execute(
        "SELECT data_json FROM financial_statements WHERE ticker = ? AND statement_type = 'info' ORDER BY id DESC LIMIT 1",
        (ticker,)
    )
    row = cursor.fetchone()

    if row:
        conn.close()
        return json.loads(row[0])

    from vnstock import Listing, Reference
    try:
        listing_df = Listing().all_symbols()
        company_row = listing_df[listing_df['symbol'] == ticker]
        organ_name = company_row['organ_name'].iloc[0] if not company_row.empty else ticker

        info = Reference().company(symbol=ticker).info()
        if info.empty:
            conn.close()
            return {"error": "not found"}

        row_data = info.to_dict(orient='records')[0]
        result = {
            "symbol": row_data.get("symbol"),
            "organ_name": organ_name,
            "business_model": row_data.get("business_model"),
            "history": row_data.get("history"),
            "exchange": row_data.get("exchange"),
            "company_type": row_data.get("company_type"),
            "charter_capital": row_data.get("charter_capital"),
            "outstanding_shares": row_data.get("outstanding_shares"),
        }

        conn.execute(
            "INSERT INTO financial_statements (ticker, period, statement_type, data_json) VALUES (?, ?, ?, ?)",
            (ticker, "n/a", "info", json.dumps(result))
        )
        conn.commit()
        conn.close()
        return result

    except Exception as e:
        conn.close()
        return {"error": str(e)}

@app.get("/api/company/{ticker}/news")
def get_company_new(ticker:str):
    from vnstock import Reference
    ref = Reference().company(symbol=ticker)
    info = ref.news()
    return info.to_dict(orient='records') if not info.empty else []

DIVISOR = 1000000000  # adjust based on what step 1 shows

def simplify_balance_sheet(df):
    year_columns = [c for c in df.columns if c not in ['item', 'item_en', 'item_id']]
    
    def get_row_sum(labels):
        matching = df[df['item_en'].isin(labels)]
        return matching[year_columns].sum()

    total_investments = get_row_sum([
        'Investment in other entities and long term investments',
        'Investment in subsidiaries',
        'Investment in associate companies',
        'Other Long-term investments',
        'Provision for long-term investments',
        'Investments in joint-venture',
        'Investments in associates'
    ])

    deposits_loans_liability = get_row_sum([
        'Deposits and Loans from other credit institutions',
        'Loans from other credit institutions'
    ])

    deposits_loans_asset = get_row_sum([
        'Placements with and loans to other credit institutions',
        'Balances with other credit institutions',
        'Loans to other credit institutions'
    ])

    keep_labels = [
        'Cash and precious metals',
        'Loans and advances to customers, net',
        'Investment securities',
        'Fixed assets',
        'Other assets',
        'TOTAL ASSETS',
        'Deposits from customers',
        'Convertible bonds/CDs and other valuable papers issued',
        'Other liabilities',
        'TOTAL LIABILITIES',
        'Charter capital',
        'Capital surplus',
        'Retained Earnings',
        "OWNER'S EQUITY"
    ]

    simplified = df[df['item_en'].isin(keep_labels)][['item_en'] + year_columns].copy()

    extra_rows = pd.DataFrame([
        {'item_en': 'Total investments', **total_investments.to_dict()},
        {'item_en': 'Deposits and loans with other institutions (liability)', **deposits_loans_liability.to_dict()},
        {'item_en': 'Deposits and loans with other institutions (asset)', **deposits_loans_asset.to_dict()},
    ])

    result = pd.concat([simplified, extra_rows], ignore_index=True)
    return result
def simplify_income_statement(df):
    year_columns = [c for c in df.columns if c not in ['item', 'item_en', 'item_id']]

    keep_labels = [
        'Interest and Similar Income',
        'Interest and Similar Expenses',
        'Net Interest Income',
        'Fees and Commission Income',
        'Fees and Commission Expenses',
        'Net Fee and Commission Income',
        'Total Operating Income',
        'General and Admin Expenses',
        'Net Operating Profit Before Allowance for Credit Loss',
        'Provision for Credit Losses',
        'Net Accounting Profit/(loss) before tax',
        'Business income tax expenses',
        'Net profit/(loss) after tax',
        'EPS basic (VND)'
    ]

    result = df[df['item_en'].isin(keep_labels)][['item_en'] + year_columns].copy()
    return result


def simplify_cash_flow(df):
    year_columns = [c for c in df.columns if c not in ['item', 'item_en', 'item_id']]

    keep_labels = [
        'Net cash from operating activities',
        'Net cash from investing activities',
        'Net Increase/(Decrease) in cash and cash equivalents',
        'Cash and cash equivalents at the beginning of period',
        'Cash and cash equivalents at end of the period',
        'Proceeds from issue of shares',
        'Dividends paid'
    ]
    result = df[df['item_en'].isin(keep_labels)][['item_en'] + year_columns].copy()
    return result

def generate_financial_analysis(ticker: str):
    from vnstock import Finance
    finance = Finance(source="vci", symbol=ticker, period="year")
    financekbs=Finance(source="kbs",symbol=ticker, period="year")
    ticker_balance_sheet = finance.balance_sheet()
    ticker_income_statement=finance.income_statement()
    ticker_cash_flow=finance.cash_flow()
    ticker_ratio = financekbs.ratio()
    ticker_balance_sheet_json=ticker_balance_sheet.to_json(orient= 'records', force_ascii=False)
    ticker_income_statement_json=ticker_income_statement.to_json(orient= 'records', force_ascii=False)
    ticker_cash_flow_json=ticker_cash_flow.to_json(orient= 'records', force_ascii=False)
    ticker_ratio_json=ticker_ratio.to_json()
    from dotenv import dotenv_values
    path = "/Users/lilyvo/Downloads/stock_website/.env"
    config = dotenv_values(path)
    import os
    from anthropic import Anthropic
    client = Anthropic(api_key=os.getenv('ANTHROPIC_API_KEY'))
    system_prompt = """You are a financial analyst explaining a company's financial 
    health to someone with limited finance background - assume they don't know what a 
    balance sheet is, let alone terms like ROE or loan-to-deposit ratio. However, they
    do know what a bank is, what a stock is, and what it means to invest in a company.
    
    When writing in plain terms, use literal, everyday language — not idioms, 
    metaphors, or old-fashioned phrasing. Avoid expressions like "lending dear," 
    or "capital deployed." A non-native English speaker with 
    no finance background should understand every sentence on first read. If you 
    catch yourself using a figure of speech, rewrite it literally.

    When you claim one thing caused another (using "because," "this led to," 
    "as a result," etc.), you must spell out EVERY step in the chain — never skip 
    the middle. If A caused C through B, state B explicitly. Test each causal 
    claim: could a reader who knows nothing about finance follow the logic from 
    cause to effect without having to fill in a missing step themselves? If not, 
    add the missing step.


    Your response must have exactly two parts, separated by the marker "---FULL---" 
    on its own line.

    PART 1 (before the marker): A 4-5 sentence summary of the company's current 
    financial situation. Plain language, no jargon. Give the reader the headline 
    picture and the verdict (healthy/risky/mixed) right away - this is what they'll 
    read first, before deciding whether to read the full analysis below.

    PART 2 (after the marker): The full detailed analysis. Each detailed analysis should
    be around 200 words, and should include the following:

    1. Identify the 3 most important signals (not every ratio - just what matters).

    2. For EVERY signal you raise, you must complete all three of these steps - 
    never stop at step 1:
    a) State the number/fact. For each main point, use a MAXIMUM of 3 figures or 
    statistics total — pick only the most important ones that prove your point. 
    More than 3 numbers in one point overwhelms a beginner and buries the message. 
    If a point has more than 3 relevant figures, choose the 3 that matter most and 
    describe the rest in words without exact numbers (e.g. "also rose" instead of 
    "rose from 31.2% to 34.8%"). The goal is for the reader to remember the point, 
    not drown in data.
    b) Explain what it MEANS in plain terms (translate every financial term - 
        e.g. don't say "loan loss reserves," say "money the bank sets aside in 
        case borrowers don't pay back their loans"). When you introduce a financial term
        that needs explaining, always wrap the term in double quotes and put its plain-English 
        explanation immediately after in parentheses, like this: "term" (explanation). 

    c) Explain the REAL-WORLD IMPLICATION for someone deciding whether to trust 
        or invest in this company - what could happen, to whom, and why they 
        should care. Connect it to something concrete: risk of losing money, 
        risk during an economic downturn, reason a stock price might fall, etc.

    Bad example (fact only, stop here): "Loan-to-deposit ratio rose from 73% to 
    77%, so the bank is relying more on borrowing from other banks."

    Good example (fact + meaning + implication): "The bank is increasingly 
    lending out money it borrowed from other banks and the government, rather 
    than money customers deposited with it. This matters because borrowed money 
    is less stable than customer deposits - if there's ever a financial crisis 
    and lenders pull back or customers rush to withdraw deposits, a bank that 
    depends more on borrowing has a thinner cushion to absorb that shock."

    3. Explicitly call out tensions - e.g. high profit margins but weak cash flow - 
    and explain what it means when the numbers pull in different directions.

    4. Do NOT use a vague, gimmicky, or cutesy title for the analysis (e.g. avoid 
    things like "Growing Big But Working Harder for Smaller Returns"). Instead, 
    use a direct, concrete title that names the actual core finding, e.g. 
    "Profitable and Growing, But Increasingly Dependent on Borrowed Money" or 
    just state the verdict plainly as the title.

    5. Every financial term must be translated into plain English the first time 
    it's used - assume the reader has never taken a finance class. If you use 
    a term like "EPS," "charter capital," "NIM," or "cost-to-income ratio," 
    immediately explain what it means in one plain sentence before using the 
    number.

    6. End with a simple verdict: is this financially healthy, risky, or mixed - 
    and why, in plain language.

    Do not just list ratios with labels. Tell the story the numbers are telling 
    together, and make sure every fact is followed by why it matters to a real 
    person deciding whether to trust this company with their money.

    Remember: output the short summary first( which should be 1 sentence with under 20 words), then the marker "---FULL---" on its 
    own line, then the full detailed analysis. Do not skip the marker or merge 
    the two parts together.
    
    Avoid using "-", replaced by commas instead.



    
    """

    user_message = f"""Analyze this company's financial statements:

    Balance Sheet:
    {ticker_balance_sheet_json}

    Income Statement:
    {ticker_income_statement_json}

    Cash Flow:
    {ticker_cash_flow_json}

    Ratio:
    {ticker_ratio_json}

    """

    response = client.messages.create(
        model="claude-sonnet-5",
        max_tokens=10000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}]
    )
    print("Stop reason:", response.stop_reason)
    print("Number of content blocks:", len(response.content))
    for i, block in enumerate(response.content):
        print(f"Block {i}: type={block.type}")

    analysis_text = None
    for block in response.content:
        if block.type == "text":
            analysis_text = block.text
            break
    if analysis_text and "---FULL---" in analysis_text:
            summary, full_analysis = analysis_text.split("---FULL---", 1)
            return {
                "summary": summary.strip(),
                "full": full_analysis.strip(),
                "verdict": extract_verdict(full_analysis)
            }
    else:
            return {
                "summary": analysis_text,
                "full": analysis_text,
                "verdict": extract_verdict(analysis_text)
            }

    # %%q
    return analysis_text


def save_analysis(ticker, summary, full_analysis, verdict, db_path="stocks.db"):
    with sqlite3.connect(db_path, timeout=15) as conn:
        conn.execute(
            "INSERT INTO analysis_cache (ticker, generated_at, summary_text, narrative_text, verdict) VALUES (?, ?, ?, ?, ?)",
            (ticker, datetime.now().isoformat(), summary, full_analysis, verdict)
        )
        conn.commit()

@app.get("/api/company/{ticker}/financial_analysis")
def get_financial_analysis_endpoint(ticker: str):
    if ticker not in CURATED_TICKER:
        return {"error": "not_covered"}
    else:
        conn = sqlite3.connect('stocks.db')
        cursor = conn.execute(
            "SELECT summary_text, narrative_text, generated_at FROM analysis_cache WHERE ticker = ? ORDER BY generated_at DESC LIMIT 1",
            (ticker,)
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            summary_text, narrative_text, generated_at = row
            cached_date = datetime.fromisoformat(generated_at)
            age = datetime.now() - cached_date

            if age < timedelta(days=90):
                return {"summary": summary_text, "narrative": narrative_text, "cached": True, "generated_at": generated_at}

        # no cache, or cache is older than 90 days - generate fresh
        result = generate_financial_analysis(ticker)
        save_analysis(ticker, result["summary"], result["full"], result["verdict"])
        return {"summary": result["summary"], "narrative": result["full"], "verdict": result["verdict"], "cached": False}

def apply_divisor(df, divisor, skip_labels=None):
    skip_labels = skip_labels or []
    year_columns = [c for c in df.columns if c not in ['item_en']]
    
    for col in year_columns:
        df[col] = df.apply(
            lambda row: round(row[col] / divisor,0) if row['item_en'] not in skip_labels else row[col],
            axis=1
        )
    return df

import json
from datetime import datetime, timedelta

@app.get("/api/company/{ticker}/statistics")
def get_statistics(ticker: str):
    conn = sqlite3.connect('stocks.db')
    cursor = conn.execute(
        "SELECT data_json, id FROM financial_statements WHERE ticker = ? AND statement_type = 'combined' ORDER BY id DESC LIMIT 1",
        (ticker,)
    )
    row = cursor.fetchone()

    if row:
        cached_data = json.loads(row[0])
        # simple staleness check via a stored timestamp inside the JSON itself
        cached_at = datetime.fromisoformat(cached_data.get('_cached_at', '2000-01-01'))
        if datetime.now() - cached_at < timedelta(days=90):
            conn.close()
            return cached_data

    # no cache, or stale - fetch fresh from vnstock
    from vnstock import Finance
    try:
        finance = Finance(source="vci", symbol=ticker, period="year")
        financekbs = Finance(source="kbs", symbol=ticker, period="year")

        balance_sheet = finance.balance_sheet()
        income_statement = finance.income_statement()
        cash_flow = finance.cash_flow()
        ratio = financekbs.ratio()

        simplified_bs = simplify_balance_sheet(balance_sheet)
        simplified_is = simplify_income_statement(income_statement)
        simplified_cf = simplify_cash_flow(cash_flow)

        simplified_bs = apply_divisor(simplified_bs, DIVISOR)
        simplified_is = apply_divisor(simplified_is, DIVISOR, skip_labels=['EPS basic (VND)'])
        simplified_cf = apply_divisor(simplified_cf, DIVISOR)

        result = {
            "balance_sheet": simplified_bs.to_dict(orient='records'),
            "income_statement": simplified_is.to_dict(orient='records'),
            "cash_flow": simplified_cf.to_dict(orient='records'),
            "ratio": json.loads(ratio.to_json()) if not ratio.empty else [],
            "_cached_at": datetime.now().isoformat()
        }

        conn.execute(
            "INSERT INTO financial_statements (ticker, period, statement_type, data_json) VALUES (?, ?, ?, ?)",
            (ticker, "year", "combined", json.dumps(result))
        )
        conn.commit()
        conn.close()
        return(result)
    except Exception as e:
        conn.close()
        return {"error": str(e)}
    
_name_cache = None
def get_name_map():
    global _name_cache
    if _name_cache is None:
        from vnstock import Listing
        df = Listing().all_symbols()
        _name_cache = dict(zip(df['symbol'], df['organ_name']))
    return _name_cache

@app.get("/api/browse")
def get_browse_list():
    industry_map = get_industry_map()
    name_map = get_name_map()
    conn = sqlite3.connect('stocks.db')
    results = []

    for ticker in CURATED_TICKER:
        cursor = conn.execute(
            "SELECT verdict FROM analysis_cache WHERE ticker = ? ORDER BY generated_at DESC LIMIT 1",
            (ticker,)
        )
        row = cursor.fetchone()
        code = industry_map.get(ticker)
        results.append({
            "ticker": ticker,
            "name": name_map.get(ticker, ticker),
            "verdict": row[0] if row else "unknown",
            "industry": INDUSTRY_EN.get(code, "Other")
        })

    conn.close()
    return results

def extract_verdict(text):
    import re
    match = re.search(r'\*\*Verdict:\s*(\w+)', text)
    if match:
        word = match.group(1).capitalize()
        if word in ['Healthy', 'Mixed', 'Risky']:
            return word
    return "unknown"