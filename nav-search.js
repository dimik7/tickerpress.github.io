const NAV_API = 'http://localhost:8000';
let navValidTickers = [];

fetch(`${NAV_API}/api/valid-tickers`)
  .then(r => r.json())
  .then(data => { navValidTickers = data.tickers || []; })
  .catch(err => console.error('Nav ticker list failed:', err));

document.addEventListener('DOMContentLoaded', () => {
  // masthead date
  const dateEl = document.getElementById('masthead-date');
  if (dateEl) {
    dateEl.textContent = new Date().toLocaleDateString('en-US', {
      year: 'numeric', month: 'long', day: 'numeric'
    }).toUpperCase();
  }

  // masthead search
  const searchInput = document.getElementById('masthead-search-input');
  const errorEl = document.getElementById('masthead-search-error');

  if (searchInput) {
    searchInput.addEventListener('keypress', (e) => {
      if (e.key !== 'Enter') return;

      const symbol = e.target.value.trim().toUpperCase();
      if (errorEl) errorEl.textContent = '';

      if (!symbol) return;

      if (navValidTickers.length === 0) {
        if (errorEl) errorEl.textContent = 'Loading…';
        return;
      }

      if (!navValidTickers.includes(symbol)) {
        if (errorEl) errorEl.textContent = 'Not found';
        return;
      }

      window.location.href = `company.html?ticker=${symbol}`;
    });

    searchInput.addEventListener('input', () => {
      if (errorEl) errorEl.textContent = '';
    });
  }
});