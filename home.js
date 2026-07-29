const API = 'http://localhost:8000';
let validTickers = [];

fetch(`${API}/api/valid-tickers`)
  .then(r => r.json())
  .then(data => {
    validTickers = data.tickers || [];
    console.log('Loaded tickers:', validTickers.length);
  })
  .catch(err => console.error('Could not load ticker list:', err));

function goToTicker() {
  const input = document.getElementById('home-search-input');
  const errorEl = document.getElementById('search-error');
  const ticker = input.value.trim().toUpperCase();

  errorEl.innerHTML = '';

  if (!ticker) {
    errorEl.textContent = 'Please enter a ticker to search.';
    return;
  }

  if (validTickers.length === 0) {
    errorEl.textContent = 'Still loading — please try again in a moment.';
    return;
  }

  if (!validTickers.includes(ticker)) {
    errorEl.innerHTML = `We couldn't find "${ticker}". Please check the spelling, or <a href="browse.html">browse our list of tickers</a>.`;
    return;
  }

  window.location.href = `company.html?ticker=${ticker}`;
}

const POPULAR = ["VCB", "FPT", "VNM", "HPG", "ACB", "MWG"];

const popularContainer = document.getElementById('popular-tickers');
if (popularContainer) {
  popularContainer.innerHTML = POPULAR.map(ticker =>
    `<a href="company.html?ticker=${ticker}" class="popular-ticker">${ticker}</a>`
  ).join('');
}

const GLOSSARY = [
  { term: "EPS", def: "Earnings per share — the profit assigned to each individual share of stock." },
  { term: "ROE", def: "Return on equity — how much profit a company generates for every dollar shareholders invested." },
  { term: "NIM", def: "Net interest margin — the gap between what a bank earns on loans and pays on deposits." },
  { term: "Charter capital", def: "The total value of stock a company has issued to raise money." },
  { term: "Cost-to-income ratio", def: "How much a company spends to run its business relative to the income it brings in." },
  { term: "Provision for credit losses", def: "Money a bank sets aside in case borrowers don't repay their loans." },
  { term: "Retained earnings", def: "Profit a company keeps and reinvests rather than paying out to shareholders." },
  { term: "Loan-to-deposit ratio", def: "How much a bank lends out compared to the deposits customers have placed with it." },
  { term: "Gross margin", def: "The percentage of revenue left after subtracting the direct cost of making a product." },
  { term: "Liquidity", def: "How easily a company can turn its assets into cash to cover short-term obligations." },
];

function loadTermsOfDay() {
  const container = document.getElementById('terms-of-day');
  if (!container) return;

  // pick 3 random, no repeats
  const shuffled = [...GLOSSARY].sort(() => Math.random() - 0.5).slice(0, 3);

  container.innerHTML = shuffled.map(t => `
    <div class="glossary-item">
      <span class="glossary-term">${t.term}</span>
      <span class="glossary-def">${t.def}</span>
    </div>
  `).join('');
}

loadTermsOfDay();
