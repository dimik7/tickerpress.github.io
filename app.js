// app.js
const urlParams = new URLSearchParams(window.location.search);
const ticker = urlParams.get('ticker') || 'VCB';
const API = 'http://localhost:8000';


fetch(`${API}/api/valid-tickers`)
  .then(r => r.json())
  .then(data => {
    if (!data.tickers.includes(ticker)) {
      document.body.innerHTML = `
        <div style="text-align:center; padding: 6rem 2rem;">
          <h1>We don't cover ${ticker}</h1>
          <p><a href="browse.html">Browse the companies we do cover</a></p>
        </div>`;
      return;
    }
    loadCompanyPage();
  });

  
fetch(`${API}/api/company/${ticker}/info`)
  .then(r => r.json())
  .then(data => {
    document.getElementById('hero-ticker').textContent = ticker;
    document.getElementById('company-name').textContent = data.organ_name || ticker;
    // ... rest of your existing info-rendering code
  })
  .catch(err => console.error('Info fetch failed:', err));

fetch(`${API}/api/company/${ticker}/prices`)
  .then(r => r.json())
  .then(data => {
    const chartData = data.map(d => ({ x: d.time, y: d.close }));
    const volumes = data.map(d => d.volume);

    const ctx = document.getElementById('priceCanvas').getContext('2d');
    const gradient = ctx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, 'rgba(139, 107, 74, 0.4)');
    gradient.addColorStop(1, 'rgba(139, 107, 74, 0.02)');

    new Chart(document.getElementById('priceCanvas'), {
      type: 'line',
      data: {
        datasets: [{
          label: 'Close price',
          data: chartData,
          borderColor: '#8b6b4a',
          backgroundColor: gradient,
          borderWidth: 2,
          pointRadius: 0,
          pointHoverRadius: 5,
          fill: true,
          tension: 0.25
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: 'index',
          intersect: false
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function(context) {
                const idx = context.dataIndex;
                return [
                  `Close: ${context.parsed.y.toLocaleString()} VND`,
                  `Volume: ${volumes[idx].toLocaleString()}`
                ];
              }
            }
          }
        },
      scales: {
        x: {
          ticks: {
            maxRotation: 0,
            autoSkip: true,
            maxTicksLimit: 12,
            callback: function(value, index) {
              const dateStr = this.getLabelForValue(value);
              const date = new Date(dateStr);
              return date.toLocaleString('en-US', { month: 'short', year: '2-digit' });
            }
          },
          grid: { display: false }
        },
        y: {
          ticks: { callback: (v) => v.toLocaleString() + ' VND' }
        }
      }
      }
    }); // <-- closes new Chart(...)
  }) // <-- closes .then(data => {...})
  .catch(err => console.error('Prices fetch failed:', err));
  //added by myself
// Fetch and display financial statistics tables
let statementsData = null;
let currentSlide = 0;
const statementOrder = ['balance_sheet', 'income_statement', 'cash_flow'];
const statementTitles = ['Balance Sheet', 'Income Statement', 'Cash Flow'];

function renderTable(rows) {
  const container = document.getElementById('stats-tables');
  container.innerHTML = '';

  if (!rows || rows.length === 0) {
    container.textContent = 'No data available.';
    return;
  }

  const yearColumns = Object.keys(rows[0]).filter(
    k => !['item', 'item_en', 'item_id'].includes(k)
  );

  const filteredRows = rows.filter(row =>
    yearColumns.some(col => row[col] !== 0 && row[col] !== null && row[col] !== undefined)
  );

  const table = document.createElement('table');

  const headerRow = document.createElement('tr');
  const labelTh = document.createElement('th');
  labelTh.textContent = '';
  headerRow.appendChild(labelTh);
  yearColumns.forEach(col => {
    const th = document.createElement('th');
    th.textContent = col;
    headerRow.appendChild(th);
  });
  table.appendChild(headerRow);

  filteredRows.forEach(rowData => {
    const tr = document.createElement('tr');
    const labelTd = document.createElement('td');
    labelTd.textContent = rowData.item_en || rowData.item || '';
    tr.appendChild(labelTd);

    yearColumns.forEach(col => {
      const td = document.createElement('td');
      const val = rowData[col];
      td.textContent = typeof val === 'number' ? val.toLocaleString() : (val ?? '');
      tr.appendChild(td);
    });
    table.appendChild(tr);
  });

  container.appendChild(table);
}

function showSlide(index) {
  currentSlide = index;
  const key = statementOrder[index];
  renderTable(statementsData[key]);

  document.querySelectorAll('.slide-nav-btn').forEach((btn, i) => {
    btn.classList.toggle('active', i === index);
  });
}

document.getElementById('prev-slide').addEventListener('click', () => {
  const newIndex = (currentSlide - 1 + statementOrder.length) % statementOrder.length;
  showSlide(newIndex);
});

document.getElementById('next-slide').addEventListener('click', () => {
  const newIndex = (currentSlide + 1) % statementOrder.length;
  showSlide(newIndex);
});

document.querySelectorAll('.slide-nav-btn').forEach((btn, i) => {
  btn.addEventListener('click', () => showSlide(i));
});

fetch(`${API}/api/company/${ticker}/statistics`)
  .then(r => r.json())
  .then(data => {
    if (data.error) {
      document.getElementById('stats-tables').textContent = 'Error: ' + data.error;
      return;
    }
    statementsData = data;
    showSlide(0);
  })
  .catch(err => {
    document.getElementById('stats-tables').textContent = 'Error loading statistics.';
    console.error('Statistics fetch failed:', err);
  });

// Hover terms
function processFinancialText(text) {
  // matches: "TERM" (explanation text, up to the closing parenthesis)
  const termPattern = /"([^"]+)"\s*\(([^)]+)\)/g;

  return text.replace(termPattern, (match, term, explanation) => {
    const safeExplanation = explanation
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
    return `<span class="fin-term" data-tooltip="${safeExplanation}">${term}</span>`;
  });
}

fetch(`${API}/api/company/${ticker}/financial_analysis`)
  .then(r => r.json())
  .then(data => {
    if (data.error === 'not_covered') {
      document.getElementById('company-financials').innerHTML =
        `<p>We don't currently cover this company. <a href="browse.html">See the companies we do cover</a>.</p>`;
      return;
    }
    document.getElementById('narrative-text').textContent = data.summary || '';
    renderZigzagAnalysis(data.narrative || '');
  })
  .catch(err => console.error('Financials fetch failed:', err));


// LEFT NAV BAR OBSERVER
const sections = document.querySelectorAll('section[id]');
const navLinks = document.querySelectorAll('#side-nav a');


const observer = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      const id = entry.target.getAttribute('id');
      navLinks.forEach(link => {
        link.classList.toggle('active', link.dataset.section === id);
      });
    }
  });
}, {
  rootMargin: '-20% 0px -70% 0px'
});

sections.forEach(section => observer.observe(section));

function formatFinancialNarrative(text) {
  let html = processFinancialText(text);
  const lines = html.split('\n').filter(line => line.trim() !== '');
  const processedLines = [];

  lines.forEach(line => {
    const trimmed = line.trim();

    // Case 1: heading ends mid-line, body text follows after the closing **
    // e.g.  "1. Profit growth has stalled.** Total assets grew from..."
    const splitMatch = trimmed.match(/^\*{0,2}(\d+)\.\s*(.+?)\*\*\s*(.+)$/);
    if (splitMatch) {
      processedLines.push(`<h3 class="fin-heading">${splitMatch[2]}</h3>`);
      processedLines.push(`<p>${applyInlineMarkdown(splitMatch[3])}</p>`);
      return;
    }

    // Case 2: heading is the whole line
    const headingMatch = trimmed.match(/^\*{0,2}(\d+)\.\s*(.+?)\*{0,2}$/);
    if (headingMatch) {
      processedLines.push(`<h3 class="fin-heading">${headingMatch[2]}</h3>`);
      return;
    }

    const bulletMatch = trimmed.match(/^[a-z]\)\s*(.+)/);
    if (bulletMatch) {
      processedLines.push(`<li>${applyInlineMarkdown(bulletMatch[1])}</li>`);
      return;
    }

    processedLines.push(`<p>${applyInlineMarkdown(trimmed)}</p>`);
  });

  let result = '';
  let inList = false;
  processedLines.forEach(line => {
    if (line.startsWith('<li>')) {
      if (!inList) { result += '<ul>'; inList = true; }
      result += line;
    } else {
      if (inList) { result += '</ul>'; inList = false; }
      result += line;
    }
  });
  if (inList) result += '</ul>';

  return result;
}

function applyInlineMarkdown(text) {
  return text
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>');
}

function renderZigzagAnalysis(narrativeText) {
  const container = document.getElementById('company-financials');
  container.innerHTML = '';

  const verdictMatch = narrativeText.match(/\*\*Verdict[\s\S]*/);
  let verdictHtml = '';
  let textWithoutVerdict = narrativeText;

  if (verdictMatch) {
    verdictHtml = formatFinancialNarrative(verdictMatch[0].trim());
    textWithoutVerdict = narrativeText.slice(0, verdictMatch.index).trim();
  }

  const parts = textWithoutVerdict.split(/\n(?=\*{0,2}\d+\.\s)/).slice(1);

  const wrapper = document.createElement('div');
  wrapper.className = 'editorial-wrapper';

  parts.forEach((part, i) => {
    const block = document.createElement('div');

    // Point 1 (i=0): text only, no image, full width
    if (i === 0) {
      block.className = 'editorial-block text-only';
      const textCol = document.createElement('div');
      textCol.className = 'editorial-text';
      textCol.innerHTML = formatFinancialNarrative(part.trim());
      block.appendChild(textCol);
      wrapper.appendChild(block);
      return;
    }

    // Point 2 (i=1): image LEFT.  Point 3 (i=2): image RIGHT.
    const imageLeft = (i % 2 === 1);
    block.className = `editorial-block ${imageLeft ? 'image-left' : 'image-right'}`;

    const imgCol = document.createElement('div');
    imgCol.className = 'editorial-image';
    const img = document.createElement('img');
    img.src = `image/${i}.jpg`;  // point 2 -> 1.jpg, point 3 -> 2.jpg
    img.alt = `Illustration ${i}`;
    imgCol.appendChild(img);

    const textCol = document.createElement('div');
    textCol.className = 'editorial-text';
    textCol.innerHTML = formatFinancialNarrative(part.trim());

    if (imageLeft) {
      block.appendChild(imgCol);
      block.appendChild(textCol);
    } else {
      block.appendChild(textCol);
      block.appendChild(imgCol);
    }
    wrapper.appendChild(block);
  });

  container.appendChild(wrapper);

  // Verdict: image LEFT (uses 3.jpg), text right
  if (verdictHtml) {
    const verdictBlock = document.createElement('div');
    verdictBlock.className = 'editorial-block image-left verdict-block';

    const imgCol = document.createElement('div');
    imgCol.className = 'editorial-image';
    const img = document.createElement('img');
    img.src = 'image/3.jpg';
    img.alt = 'Verdict illustration';
    imgCol.appendChild(img);

    const textCol = document.createElement('div');
    textCol.className = 'editorial-text';
    const heading = document.createElement('h2');
    heading.className = 'verdict-heading';
    heading.textContent = 'Verdict';
    textCol.appendChild(heading);
    const body = document.createElement('div');
    body.innerHTML = verdictHtml;
    textCol.appendChild(body);

    verdictBlock.appendChild(imgCol);
    verdictBlock.appendChild(textCol);
    container.appendChild(verdictBlock);
  }
}
