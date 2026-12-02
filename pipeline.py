# pipeline.py: everything that talks to vnstock or Claude.
# Only build_data.py calls these. The website itself never fetches anything.
import json
import os
from datetime import datetime, timedelta

import pandas as pd
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

CURATED_TICKER = ['ACB', 'BID', 'BSR', 'CTG', 'FPT', 'GAS', 'GVR', 'HDB', 'HPG', 'LPB', 'MBB', 'MSN', 'MWG', 'PLX', 'SAB', 'SHB', 'SSB', 'SSI', 'STB', 'TCB', 'TPB', 'VCB', 'VHM', 'VIB', 'VIC', 'VJC', 'VNM', 'VPB', 'VPL', 'VRE']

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


def fetch_company_names_and_industries():
    """{ticker: (name, industry)} for every curated ticker, from vnstock Listing."""
    from vnstock import Listing
    listing = Listing()
    names = listing.all_symbols()
    name_map = dict(zip(names['symbol'], names['organ_name']))
    industries = listing.symbols_by_industries()
    industry_map = dict(zip(industries['symbol'], industries['industry_code']))
    return {
        t: (name_map.get(t, t), INDUSTRY_EN.get(industry_map.get(t), "Other"))
        for t in CURATED_TICKER
    }


def fetch_info(ticker, organ_name):
    from vnstock import Reference
    info = Reference().company(symbol=ticker).info()
    if info.empty:
        return None
    row_data = info.to_dict(orient='records')[0]
    return {
        "symbol": row_data.get("symbol"),
        "organ_name": organ_name,
        "business_model": row_data.get("business_model"),
        "history": row_data.get("history"),
        "exchange": row_data.get("exchange"),
        "company_type": row_data.get("company_type"),
        "charter_capital": row_data.get("charter_capital"),
        "outstanding_shares": row_data.get("outstanding_shares"),
    }


def fetch_prices(ticker):
    from vnstock.api.quote import Quote
    q = Quote(symbol=ticker, source='VCI')
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
    df = q.history(start=start_date, end=end_date, interval='D')
    df['time'] = df['time'].astype(str)
    return df[['time', 'close', 'volume']].to_dict(orient='records')


def fetch_news(ticker):
    from vnstock import Reference
    news = Reference().company(symbol=ticker).news()
    return json.loads(news.to_json(orient='records', force_ascii=False)) if not news.empty else []


def fetch_raw_statements(ticker):
    """Raw yearly statements. Fetched once and shared by statistics and the Claude analysis."""
    from vnstock import Finance
    finance = Finance(source="vci", symbol=ticker, period="year")
    financekbs = Finance(source="kbs", symbol=ticker, period="year")
    return {
        "balance_sheet": finance.balance_sheet(),
        "income_statement": finance.income_statement(),
        "cash_flow": finance.cash_flow(),
        "ratio": financekbs.ratio(),
    }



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

def apply_divisor(df, divisor, skip_labels=None):
    skip_labels = skip_labels or []
    year_columns = [c for c in df.columns if c not in ['item_en']]
    
    for col in year_columns:
        df[col] = df.apply(
            lambda row: round(row[col] / divisor,0) if row['item_en'] not in skip_labels else row[col],
            axis=1
        )
    return df


def build_statistics(raw):
    simplified_bs = apply_divisor(simplify_balance_sheet(raw["balance_sheet"]), DIVISOR)
    simplified_is = apply_divisor(simplify_income_statement(raw["income_statement"]), DIVISOR, skip_labels=['EPS basic (VND)'])
    simplified_cf = apply_divisor(simplify_cash_flow(raw["cash_flow"]), DIVISOR)
    ratio = raw["ratio"]
    return {
        "balance_sheet": json.loads(simplified_bs.to_json(orient='records', force_ascii=False)),
        "income_statement": json.loads(simplified_is.to_json(orient='records', force_ascii=False)),
        "cash_flow": json.loads(simplified_cf.to_json(orient='records', force_ascii=False)),
        "ratio": json.loads(ratio.to_json()) if not ratio.empty else [],
        "_cached_at": datetime.now().isoformat()
    }


def summarize_prices(prices):
    """Current price and 1-year change, so Claude can judge whether the stock is cheap or expensive."""
    if not prices:
        return "not available"
    closes = [p["close"] for p in prices]
    first, last = prices[0], prices[-1]
    return json.dumps({
        "current_price": last["close"],
        "current_price_date": last["time"],
        "price_1_year_ago": first["close"],
        "change_1_year_percent": round((last["close"] / first["close"] - 1) * 100, 1),
        "high_1_year": max(closes),
        "low_1_year": min(closes),
    })


def generate_financial_analysis(ticker: str, raw, prices=None):
    """One Claude call. This is the only step in the pipeline that costs tokens."""
    ticker_balance_sheet_json = raw["balance_sheet"].to_json(orient='records', force_ascii=False)
    ticker_income_statement_json = raw["income_statement"].to_json(orient='records', force_ascii=False)
    ticker_cash_flow_json = raw["cash_flow"].to_json(orient='records', force_ascii=False)
    ticker_ratio_json = raw["ratio"].to_json()
    price_summary = summarize_prices(prices)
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

    PART 1 (before the marker): A 1 sentence summary (under 20 words) of the company's current
    financial situation. Plain language, no jargon. Give the reader the headline 
    picture and the call (Buy or Sell) with its main reason right away - this is 
    what they'll read first, before deciding whether to read the full analysis below.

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

    6. End with a recommendation on its own line, in exactly this format:
    **Verdict: Buy (high confidence)**, **Verdict: Buy (low confidence)**,
    **Verdict: Sell (low confidence)** or **Verdict: Sell (high confidence)**.

    You must choose Buy or Sell. "Mixed", "Hold" or "it depends" are not allowed.
    If the evidence is close, still pick the side you think is more likely right
    and mark it low confidence. Then, in 2 to 3 sentences, give the single main
    reason for your call and the single biggest risk that would make you wrong.

    Base the call on both the company's financial health AND whether the current
    share price looks cheap or expensive compared to its profits and assets
    (use the current price, P/E and P/B in the data). A strong company at a very
    high price can be a Sell. A weak but improving company at a very low price
    can be a Buy.

    Do not just list ratios with labels. Tell the story the numbers are telling 
    together, and make sure every fact is followed by why it matters to a real 
    person deciding whether to trust this company with their money.

    Remember: output the short summary first( which should be 1 sentence with under 20 words), then the marker "---FULL---" on its 
    own line, then the full detailed analysis. Do not skip the marker or merge 
    the two parts together.
    
    Avoid using "-", replaced by commas instead.



    
    """

    user_message = f"""Analyze this company's financial statements:

    Share price (in thousands of VND, e.g. 60.1 means 60,100 VND):
    {price_summary}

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

    analysis_text = None
    for block in response.content:
        if block.type == "text":
            analysis_text = block.text
            break
    if analysis_text is None:
        raise RuntimeError(f"Claude returned no text (stop reason: {response.stop_reason})")
    if "---FULL---" in analysis_text:
        summary, full_analysis = analysis_text.split("---FULL---", 1)
        return {
            "summary": summary.strip(),
            "full": full_analysis.strip(),
            "verdict": extract_verdict(full_analysis)
        }
    return {
        "summary": analysis_text,
        "full": analysis_text,
        "verdict": extract_verdict(analysis_text)
    }


def extract_verdict(text):
    # The prompt asks for "**Verdict: Buy (high confidence)**" but Claude sometimes moves the
    # asterisks or colon. Take the line after the last "Verdict" and look for buy/sell and the
    # confidence. Returns one of: Buy, Lean Buy, Lean Sell, Sell, or "unknown".
    import re
    if not text:
        return "unknown"
    matches = list(re.finditer(r'verdict\W*', text, re.IGNORECASE))
    if not matches:
        return "unknown"
    line = text[matches[-1].end():].split('\n', 1)[0].lower()
    call = re.search(r'\b(buy|sell)\b', line)
    if not call:
        return "unknown"
    word = call.group(1).capitalize()
    return f"Lean {word}" if "low confidence" in line else word
