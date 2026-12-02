
let allCompanies = [];


function renderCards(companies) {
  const grid = document.getElementById('browse-grid');
  grid.innerHTML = '';

  if (companies.length === 0) {
    grid.innerHTML = '<p>No companies match those filters.</p>';
    return;
  }

  companies.forEach(c => {
    const dot =
      c.verdict === 'Buy' ? 'dot-buy' :
      c.verdict === 'Lean Buy' ? 'dot-lean-buy' :
      c.verdict === 'Lean Sell' ? 'dot-lean-sell' :
      c.verdict === 'Sell' ? 'dot-sell' : 'dot-unknown';

    const card = document.createElement('a');
    card.className = 'stock-card';
    card.href = `company.html?ticker=${c.ticker}`;
    card.innerHTML = `
    <div class="stock-card-header">
        <span class="verdict-dot ${dot}"></span>
        <span class="stock-ticker">${c.ticker}</span>
    </div>
    <div class="stock-name">${c.name}</div>
    `;
    grid.appendChild(card);
  });
}



/*checkbox filters*/
function buildIndustryFilters(companies) {
  const container = document.getElementById('industry-filters');
  const counts = {};
  companies.forEach(c => {
    counts[c.industry] = (counts[c.industry] || 0) + 1;
  });

  container.innerHTML = Object.keys(counts).sort().map(ind => `
    <label class="filter-checkbox">
      <input type="checkbox" class="filter-industry" value="${ind}">
      <span>${ind} (${counts[ind]})</span>
    </label>
  `).join('');

  container.querySelectorAll('.filter-industry').forEach(cb => {
    cb.addEventListener('change', applyFilters);
  });
}
document.getElementById('clear-filters').addEventListener('click', () => {
  document.querySelectorAll('.filter-industry, .filter-verdict').forEach(cb => cb.checked = false);
  renderCards(allCompanies);
});

function applyFilters() {
  const industries = [...document.querySelectorAll('.filter-industry:checked')]
    .map(cb => cb.value);
  const verdicts = [...document.querySelectorAll('.filter-verdict:checked')]
    .map(cb => cb.value);

  const filtered = allCompanies.filter(c =>
    (industries.length === 0 || industries.includes(c.industry)) &&
    (verdicts.length === 0 || verdicts.includes(c.verdict))
  );

  renderCards(filtered);
}
document.querySelectorAll('.filter-verdict').forEach(cb => {
  cb.addEventListener('change', applyFilters);
});
/*-----*/

fetch('data/browse.json')
  .then(r => r.json())
  .then(companies => {
    allCompanies = companies;
    buildIndustryFilters(companies);
    renderCards(companies);
  })
  .catch(err => console.error('Browse fetch failed:', err));


const dateEl = document.getElementById('masthead-date');
if (dateEl) {
  dateEl.textContent = new Date().toLocaleDateString('en-US', {
    year: 'numeric', month: 'long', day: 'numeric'
  }).toUpperCase();
}