const businessSelect = document.querySelector('#business-select');
const itemSelect = document.querySelector('#item-select');
const stockRows = document.querySelector('#stock-rows');
const graphCanvas = document.querySelector('#graph-canvas');
const routeCopy = document.querySelector('#route-copy');
const relatedResults = document.querySelector('#related-results');
const searchForm = document.querySelector('#search-form');
const graphRagForm = document.querySelector('#graph-rag-form');
const graphRagPrompt = document.querySelector('#graph-rag-prompt');
const graphRagResults = document.querySelector('#graph-rag-results');
const pipelinePanel = document.querySelector('#pipeline-panel');
const pipelineSteps = document.querySelector('#pipeline-steps');
const pipelineModelOperations = document.querySelector('#pipeline-model-operations');
const pipelineStepElements = new Map();
let pipelineProgressQueue = [];
let pipelineProgressTimer = null;
let pipelineAnimationFrame = null;
let pipelineProgressAnimating = false;
let lastQueuedProgress = 0;
const overviewLowStockRows = document.querySelector('#overview-low-stock-rows');
const pageViews = [...document.querySelectorAll('[data-page-view]')];
const navLinks = [...document.querySelectorAll('.nav-link')];
const nodeColors = {
  item: '#39836b',
  stock: '#bf943e',
  location: '#6e8eaa',
  movement: '#c46c53',
  category: '#8d87b0',
  user: '#89948d',
};

async function requestJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Request failed (${response.status})`);
  }
  return response.json();
}

function setMessage(selector, message) {
  document.querySelector(selector).textContent = message;
}

function showPageView(pageName, updateUrl = true) {
  const viewExists = pageViews.some((view) => view.dataset.pageView === pageName);
  const activePage = viewExists ? pageName : 'overview';
  for (const view of pageViews) {
    view.hidden = view.dataset.pageView !== activePage;
  }
  for (const link of navLinks) {
    const isActive = link.hash === `#${activePage}`;
    link.classList.toggle('is-active', isActive);
    if (isActive) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (updateUrl && window.location.hash !== `#${activePage}`) {
    window.history.pushState({ pageName: activePage }, '', `#${activePage}`);
  }
}

function renderRouteSteps(labels) {
  const container = document.querySelector('#route-steps');
  container.replaceChildren();
  labels.forEach((label, index) => {
    if (index > 0) {
      const arrow = document.createElement('span');
      arrow.className = 'route-arrow';
      arrow.textContent = '›';
      container.append(arrow);
    }
    const step = document.createElement('span');
    step.className = `route-step${index === 1 ? ' is-active' : ''}`;
    step.textContent = label;
    container.append(step);
  });
}

function addCell(row, value, className = '') {
  const cell = document.createElement('td');
  if (className) cell.className = className;
  cell.textContent = value;
  row.append(cell);
  return cell;
}

function renderStock(rows) {
  stockRows.replaceChildren();
  document.querySelector('#record-count').textContent = `${rows.length} ${rows.length === 1 ? 'record' : 'records'}`;
  if (!rows.length) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.className = 'empty-state';
    cell.colSpan = 5;
    cell.textContent = 'No stock records match this view.';
    row.append(cell);
    stockRows.append(row);
    return;
  }

  for (const stock of rows) {
    const row = document.createElement('tr');
    const itemCell = document.createElement('td');
    const itemName = document.createElement('span');
    itemName.className = 'item-name';
    itemName.textContent = stock.item_name;
    const sku = document.createElement('span');
    sku.className = 'item-sku';
    sku.textContent = stock.sku;
    itemCell.append(itemName, sku);
    row.append(itemCell);
    addCell(row, stock.location_name);
    addCell(row, String(stock.on_hand), 'quantity');
    addCell(row, String(stock.low_stock_threshold ?? stock.threshold), 'quantity');
    const statusCell = document.createElement('td');
    const status = document.createElement('span');
    const isLow = stock.is_at_or_below_threshold === true || stock.is_at_or_below_threshold === 'true';
    status.className = `status-pill ${isLow ? 'is-low' : 'is-ok'}`;
    status.textContent = isLow ? 'At / below' : 'In range';
    statusCell.append(status);
    row.append(statusCell);
    stockRows.append(row);
  }
}

function renderOverviewLowStock(rows) {
  overviewLowStockRows.replaceChildren();
  const preview = rows.slice(0, 5);
  document.querySelector('#overview-low-stock-count').textContent = `${rows.length} ${rows.length === 1 ? 'record' : 'records'}`;
  if (!preview.length) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.className = 'empty-state';
    cell.colSpan = 4;
    cell.textContent = 'No items are currently at or below threshold.';
    row.append(cell);
    overviewLowStockRows.append(row);
    return;
  }

  for (const stock of preview) {
    const row = document.createElement('tr');
    const itemCell = document.createElement('td');
    const itemName = document.createElement('span');
    itemName.className = 'item-name';
    itemName.textContent = stock.item_name;
    const sku = document.createElement('span');
    sku.className = 'item-sku';
    sku.textContent = stock.sku;
    itemCell.append(itemName, sku);
    row.append(itemCell);
    addCell(row, stock.location_name);
    addCell(row, String(stock.on_hand), 'quantity');
    addCell(row, String(stock.threshold), 'quantity');
    overviewLowStockRows.append(row);
  }
}

function graphNodePosition(node, index, sameTypeCount, selectedItemId) {
  if (node.id === `item:${selectedItemId}`) return { x: 640, y: 260 };
  const y = 55 + (405 / (sameTypeCount + 1)) * (index + 1);
  const columns = {
    user: 75,
    movement: 250,
    category: 815,
    item: 950,
    stock: 1080,
    location: 1210,
  };
  const x = columns[node.type] ?? 535;
  return { x, y };
}

function createSvgElement(name, attributes = {}) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  return element;
}

function renderGraphEmptyState(message) {
  graphCanvas.replaceChildren();
  const notice = createSvgElement('text', {
    x: 640,
    y: 260,
    'text-anchor': 'middle',
    class: 'graph-placeholder',
  });
  notice.textContent = message;
  graphCanvas.append(notice);
}

function renderGraph(payload, highlights = null) {
  graphCanvas.replaceChildren();
  if (!payload.nodes.length) return;
  const highlightedNodes = new Set(highlights?.nodes ?? []);
  const highlightedEdges = new Set(
    (highlights?.edges ?? []).map((edge) => `${edge.source}\u0000${edge.relation}\u0000${edge.target}`),
  );
  const center = payload.nodes.find((node) => node.id === `item:${payload.selected_item_id}`);
  const grouped = {};
  for (const node of payload.nodes) {
    if (node === center) continue;
    (grouped[node.type] ??= []).push(node);
  }
  const positions = new Map();
  positions.set(center.id, { x: 640, y: 260 });
  for (const [type, nodes] of Object.entries(grouped)) {
    nodes.forEach((node, index) => positions.set(node.id, graphNodePosition(node, index, nodes.length, payload.selected_item_id)));
  }

  for (const edge of payload.edges) {
    const start = positions.get(edge.source);
    const end = positions.get(edge.target);
    if (!start || !end) continue;
    const edgeKey = `${edge.source}\u0000${edge.relation}\u0000${edge.target}`;
    const isHighlighted = highlightedEdges.has(edgeKey);
    graphCanvas.append(createSvgElement('line', {
      x1: start.x,
      y1: start.y,
      x2: end.x,
      y2: end.y,
      class: `graph-edge${isHighlighted ? ' is-context' : ''}`,
    }));
    const label = createSvgElement('text', {
      x: (start.x + end.x) / 2,
      y: (start.y + end.y) / 2 - 5,
      class: `graph-edge-label${isHighlighted ? ' is-context' : ''}`,
    });
    label.textContent = edge.relation.replaceAll('_', ' ').toLowerCase();
    graphCanvas.append(label);
  }

  for (const node of payload.nodes) {
    const point = positions.get(node.id);
    const group = createSvgElement('g', {
      class: `graph-node ${node.type}${node === center ? ' selected' : ''}${highlightedNodes.has(node.id) ? ' is-context' : ''}`,
      transform: `translate(${point.x}, ${point.y})`,
    });
    const rectWidth = node === center ? 184 : 128;
    const rectHeight = node === center ? 58 : 42;
    group.append(createSvgElement('rect', {
      x: -rectWidth / 2,
      y: -rectHeight / 2,
      width: rectWidth,
      height: rectHeight,
    }));
    const text = createSvgElement('text', { x: 0, y: 0 });
    const label = node.label.length > 23 ? `${node.label.slice(0, 21)}...` : node.label;
    text.textContent = label;
    const title = createSvgElement('title');
    title.textContent = `${node.type}: ${node.label}`;
    group.append(text, title);
    graphCanvas.append(group);
  }
}

async function loadGraph() {
  if (!businessSelect.value) return;
  if (!itemSelect.value) {
    renderGraphEmptyState('No item selected. Choose an item to explore its graph.');
    return;
  }
  try {
    const payload = await requestJson(`/api/items/${encodeURIComponent(itemSelect.value)}/graph?business_id=${encodeURIComponent(businessSelect.value)}`);
    renderGraph(payload);
  } catch (error) {
    renderGraphEmptyState(error.message);
  }
}

async function loadItems() {
  const rows = await requestJson(`/api/stock/${encodeURIComponent(businessSelect.value)}`);
  const items = new Map(rows.map((row) => [row.item_id, { item_id: row.item_id, sku: row.sku, item_name: row.item_name }]));
  itemSelect.replaceChildren();
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = 'Choose an item to explore...';
  itemSelect.append(placeholder);
  for (const item of items.values()) {
    const option = document.createElement('option');
    option.value = item.item_id;
    option.textContent = `${item.sku} · ${item.item_name}`;
    itemSelect.append(option);
  }
  itemSelect.value = items.size ? items.values().next().value.item_id : '';
  await loadGraph();
}

async function loadBusiness() {
  const businessId = businessSelect.value;
  if (!businessId) return;
  const [summary, rows, lowStock] = await Promise.all([
    requestJson(`/api/summary/${encodeURIComponent(businessId)}`),
    requestJson(`/api/stock/${encodeURIComponent(businessId)}`),
    requestJson(`/api/low-stock/${encodeURIComponent(businessId)}`),
  ]);
  document.querySelector('#workspace-name').textContent = summary.business_name.toUpperCase();
  document.querySelector('#item-count').textContent = summary.item_count;
  document.querySelector('#location-count').textContent = summary.location_count;
  document.querySelector('#low-stock-count').textContent = summary.low_stock_count;
  document.querySelector('#movement-count').textContent = summary.movement_count;
  renderOverviewLowStock(lowStock.results);
  renderStock(rows);
  setMessage('#table-message', 'Showing all locations');
  await loadItems();
}

async function runLowStockQuery() {
  const businessId = businessSelect.value;
  const response = await requestJson(`/api/low-stock/${encodeURIComponent(businessId)}`);
  renderStock(response.results.map((row) => ({
    ...row,
    low_stock_threshold: row.threshold,
    is_at_or_below_threshold: true,
  })));
  setMessage('#table-message', 'Low-stock results came directly from the knowledge graph.');
  routeCopy.textContent = 'The application traversed stock and location relationships, applied the threshold rule, and returned structured rows.';
  document.querySelector('#bedrock-calls').textContent = response.bedrock_calls;
  document.querySelector('#answer-mode').textContent = 'Graph + code';
  renderRouteSteps(['Question', 'Stock graph + threshold rule', 'Structured rows']);
}

async function runRelatedQuery() {
  const businessId = businessSelect.value;
  const itemId = itemSelect.value;
  if (!itemId) return;
  const response = await requestJson(`/api/items/${encodeURIComponent(itemId)}/related?business_id=${encodeURIComponent(businessId)}`);
  const neighborhood = await requestJson(`/api/items/${encodeURIComponent(itemId)}/graph?business_id=${encodeURIComponent(businessId)}`);
  const highlightedEdges = response.results.map((row) => ({
    source: `item:${itemId}`,
    target: `item:${row.item_id}`,
    relation: row.relationship_type,
  }));
  renderGraph(neighborhood, {
    nodes: [`item:${itemId}`, ...response.results.map((row) => `item:${row.item_id}`)],
    edges: highlightedEdges,
  });
  relatedResults.replaceChildren();
  const heading = document.createElement('strong');
  heading.textContent = response.results.length ? 'Graph traversal found: ' : 'No explicit item links for this record.';
  relatedResults.append(heading);
  if (response.results.length) {
    relatedResults.append(document.createTextNode(response.results.map((row) => `${row.item_name} (${row.relationship_type.toLowerCase().replaceAll('_', ' ')})`).join(' · ')));
  }
  relatedResults.hidden = false;
  setMessage('#graph-message', `${response.results.length} related item path(s) highlighted.`);
  routeCopy.textContent = 'The application followed explicit item-to-item edges and formatted the matching records without model generation.';
  document.querySelector('#bedrock-calls').textContent = response.bedrock_calls;
  document.querySelector('#answer-mode').textContent = 'Graph traversal';
  document.querySelector('#embedding-calls').textContent = '0';
  renderRouteSteps(['Question', 'Knowledge graph traversal', 'Related items']);
}

function appendResultSection(title, rows, formatRow) {
  if (!rows.length) return;
  const section = document.createElement('section');
  section.className = 'rag-result-section';
  const heading = document.createElement('strong');
  heading.className = 'rag-result-title';
  heading.textContent = title;
  section.append(heading);
  for (const row of rows) {
    const line = document.createElement('div');
    line.className = 'rag-result-line';
    formatRow(line, row);
    section.append(line);
  }
  graphRagResults.append(section);
}

function resetPipelineProgress() {
  if (pipelineProgressTimer) window.clearTimeout(pipelineProgressTimer);
  if (pipelineAnimationFrame) window.cancelAnimationFrame(pipelineAnimationFrame);
  pipelineProgressQueue = [];
  pipelineProgressTimer = null;
  pipelineAnimationFrame = null;
  pipelineProgressAnimating = false;
  lastQueuedProgress = 0;
  pipelineStepElements.clear();
  pipelineSteps.replaceChildren();
  pipelineModelOperations.replaceChildren();
  pipelineModelOperations.hidden = true;
  document.querySelector('#pipeline-progress').value = 0;
  document.querySelector('#pipeline-percent').textContent = '0%';
  document.querySelector('#pipeline-status').textContent = 'Starting retrieval pipeline...';
  document.querySelector('#pipeline-model-status').textContent = 'No LLM call reported.';
  pipelinePanel.hidden = false;
}

function enqueuePipelineProgress(targetProgress) {
  if (targetProgress <= lastQueuedProgress) return;
  lastQueuedProgress = targetProgress;
  pipelineProgressQueue.push(targetProgress);
  if (!pipelineProgressAnimating) animateNextPipelineProgress();
}

function animateNextPipelineProgress() {
  const nextProgress = pipelineProgressQueue.shift();
  if (nextProgress == null) {
    pipelineProgressAnimating = false;
    if (lastQueuedProgress === 100) {
      document.querySelector('#pipeline-status').textContent = 'Pipeline complete';
    }
    return;
  }

  pipelineProgressAnimating = true;
  const progressBar = document.querySelector('#pipeline-progress');
  const progressText = document.querySelector('#pipeline-percent');
  const startProgress = Number(progressBar.value);
  const startTime = performance.now();
  const durationMs = 180;

  function drawFrame(now) {
    const fraction = Math.min(1, (now - startTime) / durationMs);
    const displayValue = startProgress + (nextProgress - startProgress) * fraction;
    progressBar.value = displayValue;
    progressText.textContent = `${Math.round(displayValue)}%`;
    if (fraction < 1) {
      pipelineAnimationFrame = window.requestAnimationFrame(drawFrame);
      return;
    }
    progressBar.value = nextProgress;
    pipelineProgressTimer = window.setTimeout(animateNextPipelineProgress, 85);
  }

  pipelineAnimationFrame = window.requestAnimationFrame(drawFrame);
}

function updatePipelineStep(event) {
  let row = pipelineStepElements.get(event.step_id);
  if (!row) {
    row = document.createElement('li');
    row.className = 'pipeline-step';
    row.dataset.stepId = event.step_id;
    pipelineStepElements.set(event.step_id, row);
    pipelineSteps.append(row);
  }
  row.className = `pipeline-step is-${event.status}`;
  row.replaceChildren();
  const detail = document.createElement('span');
  detail.textContent = `${event.label}: ${event.detail}`;
  const state = document.createElement('span');
  state.className = 'pipeline-step-status';
  state.textContent = event.status;
  row.append(detail, state);
  enqueuePipelineProgress(event.progress);
  document.querySelector('#pipeline-status').textContent = `${event.label} · ${event.status}`;

  if (event.step_id === 'bedrock' && event.status === 'skipped') {
    document.querySelector('#pipeline-model-status').textContent = event.detail;
  }
}

function updateModelOperation(event) {
  const provider = event.provider || 'Model provider';
  const model = event.model_id ? ` / ${event.model_id}` : '';
  const operation = event.operation || 'model request';
  document.querySelector('#pipeline-model-status').textContent = `${provider}${model} · ${operation} · ${event.status || 'running'}`;
  pipelineModelOperations.hidden = false;
  const row = document.createElement('li');
  const details = [event.detail, event.input_tokens != null ? `input ${event.input_tokens} tokens` : '', event.output_tokens != null ? `output ${event.output_tokens} tokens` : ''].filter(Boolean);
  row.textContent = details.join(' · ') || `${operation} ${event.status || 'running'}`;
  pipelineModelOperations.append(row);
  if (event.progress != null) {
      enqueuePipelineProgress(event.progress);
  }
}

function handlePipelineEvent(event) {
  if (event.type === 'progress') updatePipelineStep(event);
  else if (event.type === 'model_call') updateModelOperation(event);
  else if (event.type === 'result') return event.payload;
  else if (event.type === 'error') throw new Error(event.message || 'Pipeline failed');
  return null;
}

async function consumePipelineStream(response) {
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Request failed (${response.status})`);
  }
  if (!response.body) throw new Error('The browser could not read pipeline progress.');

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let result = null;
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const frames = buffer.split('\n\n');
    buffer = frames.pop() || '';
    for (const frame of frames) {
      const dataLine = frame.split('\n').find((line) => line.startsWith('data: '));
      if (dataLine) result = handlePipelineEvent(JSON.parse(dataLine.slice(6))) || result;
    }
    if (done) break;
  }
  if (buffer.startsWith('data: ')) result = handlePipelineEvent(JSON.parse(buffer.slice(6))) || result;
  if (!result) throw new Error('Pipeline ended without a result.');
  return result;
}

async function runGraphRagQuery(event) {
  event.preventDefault();
  const query = document.querySelector('#graph-rag-query').value.trim();
  graphRagResults.replaceChildren();
  graphRagResults.hidden = false;
  relatedResults.hidden = true;
  resetPipelineProgress();
  const response = await fetch('/api/graph-rag/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ business_id: businessSelect.value, query }),
  });
  const payload = await consumePipelineStream(response);
  document.querySelector('#pipeline-status').textContent = 'Pipeline steps complete; display finishing.';

  appendResultSection('Inventory facts', payload.stock_facts, (line, row) => {
    line.textContent = `${row.item_name} at ${row.location_name}: ${row.on_hand} on hand; threshold ${row.threshold}${row.is_at_or_below_threshold ? ' (at or below)' : ''}`;
  });
  appendResultSection('Related graph entities', payload.related_items, (line, row) => {
    line.textContent = `${row.item_name} (${row.relationship_type.toLowerCase().replaceAll('_', ' ')})`;
  });
  if (payload.graph_message) {
    appendResultSection('Graph context', [payload.graph_message], (line, message) => {
      line.textContent = message;
    });
  }
  appendResultSection('Document evidence', payload.sources, (line, row) => {
    line.textContent = `${row.source} · chunk ${row.chunk_index}`;
  });
  if (!graphRagResults.childElementCount) {
    const empty = document.createElement('div');
    empty.className = 'rag-result-line';
    empty.textContent = 'No matching document passages or inventory entities were found.';
    graphRagResults.append(empty);
  }

  if (payload.graph_neighborhood) {
    const selectedItemId = payload.graph_neighborhood.selected_item_id;
    itemSelect.value = selectedItemId;
    renderGraph(payload.graph_neighborhood, payload.graph_highlights);
    setMessage('#graph-message', `Highlighted graph context for ${selectedItemId}.`);
  } else {
    itemSelect.value = '';
    renderGraphEmptyState(payload.graph_message || 'No related graph item was found for this question.');
    setMessage('#graph-message', 'No matching product/location graph path was found.');
  }
  routeCopy.textContent = 'Local document retrieval and LlamaIndex graph traversal returned cited evidence without generation or embedding calls.';
  document.querySelector('#bedrock-calls').textContent = payload.bedrock_calls;
  document.querySelector('#embedding-calls').textContent = payload.embedding_calls;
  document.querySelector('#answer-mode').textContent = 'Evidence only';
  renderRouteSteps(['Question', 'Local document retrieval', 'Graph traversal', 'Cited evidence']);
}

graphRagPrompt.addEventListener('change', async () => {
  const option = graphRagPrompt.selectedOptions[0];
  if (!option.value) return;
  document.querySelector('#graph-rag-query').value = option.value;
  const targetBusiness = option.dataset.businessId;
  if (targetBusiness && targetBusiness !== businessSelect.value) {
    businessSelect.value = targetBusiness;
    relatedResults.hidden = true;
    await loadBusiness();
  }
});

async function searchStock(event) {
  event.preventDefault();
  const query = document.querySelector('#stock-search').value.trim();
  const rows = await requestJson(`/api/stock/${encodeURIComponent(businessSelect.value)}?search=${encodeURIComponent(query)}`);
  renderStock(rows);
  setMessage('#table-message', query ? `Search results for “${query}”` : 'Showing all locations');
}

async function start() {
  try {
    showPageView(window.location.hash.slice(1) || 'overview', false);
    const businesses = await requestJson('/api/businesses');
    for (const business of businesses) {
      const option = document.createElement('option');
      option.value = business.business_id;
      option.textContent = business.business_name;
      businessSelect.append(option);
    }
    await loadBusiness();
    setMessage('#graph-message', 'Choose an item or trace its explicit relationships.');
  } catch (error) {
    setMessage('#table-message', `Could not load local data: ${error.message}`);
  }
}

businessSelect.addEventListener('change', () => {
  relatedResults.hidden = true;
  loadBusiness().catch((error) => setMessage('#table-message', error.message));
});
itemSelect.addEventListener('change', () => {
  relatedResults.hidden = true;
  loadGraph();
});
for (const link of navLinks) {
  link.addEventListener('click', (event) => {
    event.preventDefault();
    showPageView(link.hash.slice(1));
  });
}
window.addEventListener('popstate', () => showPageView(window.location.hash.slice(1), false));
searchForm.addEventListener('submit', (event) => searchStock(event).catch((error) => setMessage('#table-message', error.message)));
document.querySelector('#low-stock-filter').addEventListener('click', () => runLowStockQuery().catch((error) => setMessage('#table-message', error.message)));
document.querySelector('#review-low-stock').addEventListener('click', () => {
  showPageView('inventory');
  runLowStockQuery().catch((error) => setMessage('#table-message', error.message));
});
document.querySelector('#related-query').addEventListener('click', () => runRelatedQuery().catch((error) => setMessage('#graph-message', error.message)));
graphRagForm.addEventListener('submit', (event) => runGraphRagQuery(event).catch((error) => {
  document.querySelector('#pipeline-status').textContent = 'Pipeline stopped';
  document.querySelector('#pipeline-model-status').textContent = error.message;
  graphRagResults.replaceChildren();
  graphRagResults.hidden = false;
  const message = document.createElement('div');
  message.className = 'rag-result-line';
  message.textContent = error.message;
  graphRagResults.append(message);
}));
document.querySelector('#reset-stock').addEventListener('click', () => {
  document.querySelector('#stock-search').value = '';
  loadBusiness().catch((error) => setMessage('#table-message', error.message));
});

start();
