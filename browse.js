const API = 'http://localhost:8000';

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
      c.verdict === 'Healthy' ? 'dot-green' :
      c.verdict === 'Mixed' ? 'dot-yellow' :
      c.verdict === 'Risky' ? 'dot-red' : 'dot-red';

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



function buildIndustryFilters(companies) {
  const container = document.getElementById('industry-filters');
  const counts = {};
  companies.forEach(c => {
    counts[c.industry] = (counts[c.industry] || 0) + 1;
  });

  container.innerHTML = Object.keys(counts).sort().map(ind =>
    `<button class="filter-pill" data-type="industry" data-value="${ind}">${ind} (${counts[ind]})</button>`
  ).join('');

  attachPillListeners();
}

function attachPillListeners() {
  document.querySelectorAll('.filter-pill').forEach(pill => {
    pill.onclick = () => {
      pill.classList.toggle('active');
      applyFilters();
    };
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
document.getElementById('clear-filters').addEventListener('click', () => {
  document.querySelectorAll('.filter-pill').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.filter-verdict').forEach(cb => cb.checked = false);
  renderCards(allCompanies);
});
/*-----*/

fetch(`${API}/api/browse`)
  .then(r => r.json())
  .then(companies => {
    allCompanies = companies;
    buildIndustryFilters(companies);
    renderCards(companies);
  })
  .catch(err => console.error('Browse fetch failed:', err));


document.getElementById('clear-filters').addEventListener('click', () => {
  document.querySelectorAll('.filter-pill').forEach(p => p.classList.remove('active'));
  renderCards(allCompanies);
});


fetch(`${API}/api/company/${ticker}/info`)
  .then(r => r.json())
  .then(data => {
    document.getElementById('hero-ticker').textContent = ticker;
    document.getElementById('company-name').textContent = data.organ_name || ticker;
    // ... rest of your existing info-rendering code
  })
  .catch(err => console.error('Info fetch failed:', err));

  
attachPillListeners();

const dateEl = document.getElementById('masthead-date');
if (dateEl) {
  dateEl.textContent = new Date().toLocaleDateString('en-US', {
    year: 'numeric', month: 'long', day: 'numeric'
  }).toUpperCase();
}