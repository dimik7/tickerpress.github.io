# build_data.py: the only script that fetches anything.
#
# For every curated ticker it fetches only what is missing from stocks.db, saves it,
# then exports static JSON files to data/ for the website to read.
#
#   python build_data.py                          fetch what's missing, then export
#   python build_data.py --export-only            no network, just rewrite data/ from the database
#   python build_data.py --export-only --recompute-verdicts   re-read verdicts from saved analyses
#   python build_data.py --refresh prices news    also re-fetch prices and news for every ticker
#   python build_data.py --refresh analysis --only VCB FPT   re-run Claude for just these tickers
#
# Kinds: info, prices, news, statistics, analysis (analysis is the only one that costs tokens).
import argparse
import json
import os
import time
from datetime import datetime

import database as db
import pipeline

KINDS = ["info", "prices", "news", "statistics", "analysis"]
VNSTOCK_PAUSE_SECONDS = 4
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


def ensure_companies(refresh):
    missing = [t for t in pipeline.CURATED_TICKER if db.get_company(t) is None]
    if not missing and not refresh:
        return
    print("Fetching company names and industries...")
    for ticker, (name, industry) in pipeline.fetch_company_names_and_industries().items():
        db.save_company(ticker, name, industry)


def update_ticker(ticker, refresh):
    def needed(kind, existing):
        return kind in refresh or existing is None

    company = db.get_company(ticker) or {"name": ticker}

    if needed("info", db.get_latest(ticker, "info")):
        info = pipeline.fetch_info(ticker, company["name"])
        if info:
            db.save_data(ticker, "info", info)
            print("   info: fetched")

    if needed("prices", db.get_latest(ticker, "prices")):
        db.save_data(ticker, "prices", pipeline.fetch_prices(ticker))
        print("   prices: fetched")

    if needed("news", db.get_latest(ticker, "news")):
        db.save_data(ticker, "news", pipeline.fetch_news(ticker))
        print("   news: fetched")

    need_stats = needed("statistics", db.get_latest(ticker, "combined"))
    need_analysis = needed("analysis", db.get_latest_analysis(ticker))
    if need_stats or need_analysis:
        raw = pipeline.fetch_raw_statements(ticker)
        if need_stats:
            db.save_data(ticker, "combined", pipeline.build_statistics(raw))
            print("   statistics: fetched")
        if need_analysis:
            print("   analysis: calling Claude...")
            result = pipeline.generate_financial_analysis(ticker, raw, db.get_latest(ticker, "prices"))
            db.save_analysis(ticker, result["summary"], result["full"], result["verdict"])
            print(f"   analysis: saved (verdict {result['verdict']})")


def write_json(name, data):
    with open(os.path.join(DATA_DIR, name), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)


def export():
    os.makedirs(DATA_DIR, exist_ok=True)
    browse = []
    for ticker in pipeline.CURATED_TICKER:
        company = db.get_company(ticker) or {"name": ticker, "sector": "Other"}
        analysis = db.get_latest_analysis(ticker) or {}
        write_json(f'{ticker}.json', {
            "ticker": ticker,
            "name": company["name"],
            "info": db.get_latest(ticker, "info"),
            "prices": db.get_latest(ticker, "prices") or [],
            "news": db.get_latest(ticker, "news") or [],
            "statistics": db.get_latest(ticker, "combined"),
            "summary": analysis.get("summary"),
            "narrative": analysis.get("narrative"),
            "verdict": analysis.get("verdict") or "unknown",
            "analysis_generated_at": analysis.get("generated_at"),
        })
        browse.append({
            "ticker": ticker,
            "name": company["name"],
            "verdict": analysis.get("verdict") or "unknown",
            "industry": company["sector"] or "Other",
        })
    write_json('browse.json', browse)
    write_json('tickers.json', {"tickers": pipeline.CURATED_TICKER, "built_at": datetime.now().isoformat()})
    print(f"Exported {len(pipeline.CURATED_TICKER)} companies to {DATA_DIR}")


def main():
    parser = argparse.ArgumentParser(description="Fetch missing stock data into stocks.db and export it for the website.")
    parser.add_argument('--refresh', nargs='+', choices=KINDS + ["all"], default=[],
                        help="re-fetch these kinds even if already stored")
    parser.add_argument('--only', nargs='+', metavar='TICKER', help="limit fetching to these tickers")
    parser.add_argument('--export-only', action='store_true', help="skip fetching, just export from the database")
    parser.add_argument('--recompute-verdicts', action='store_true',
                        help="re-read verdicts from the stored analysis text (no Claude calls)")
    args = parser.parse_args()

    if args.recompute_verdicts:
        print(f"Recomputed verdicts for {db.recompute_verdicts(pipeline.extract_verdict)} stored analyses")

    refresh = set(KINDS) if "all" in args.refresh else set(args.refresh)
    tickers = [t.upper() for t in args.only] if args.only else pipeline.CURATED_TICKER
    unknown = [t for t in tickers if t not in pipeline.CURATED_TICKER]
    if unknown:
        parser.error(f"not in CURATED_TICKER: {', '.join(unknown)}")

    if not args.export_only:
        ensure_companies(refresh)
        failed = []
        for i, ticker in enumerate(tickers, 1):
            print(f"[{i}/{len(tickers)}] {ticker}")
            for attempt in (1, 2):
                try:
                    update_ticker(ticker, refresh)
                    break
                # vnstock exits the process (SystemExit) when its 60 requests/minute limit is hit
                except (Exception, SystemExit) as e:
                    if attempt == 1:
                        print(f"   failed ({str(e).strip()[:80] or 'rate limit'}), waiting 60s to retry")
                        time.sleep(60)
                    else:
                        # keep whatever was stored before and move on
                        print(f"   FAILED: {str(e).strip()[:200]}")
                        failed.append(ticker)
            # stay well under vnstock's free limit of 60 requests per minute
            time.sleep(VNSTOCK_PAUSE_SECONDS)
        if failed:
            print(f"\nFailed (rerun later to fill in): {', '.join(failed)}")

    export()


if __name__ == '__main__':
    main()
