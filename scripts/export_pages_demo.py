"""
Exports a zero-backend interactive browser demo into ./docs for GitHub Pages
directly from the real StockPilot Python + NetworkX + LlamaIndex engine.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from stockpilot.data import load_sample_data
from stockpilot.documents import load_document_chunks
from stockpilot.graph import build_knowledge_graph
from stockpilot.graph_rag import retrieve_graph_rag_context
from stockpilot.llama_graph import build_llama_index_graph
from stockpilot.service import (
    get_business_summary,
    get_item_neighborhood,
    get_low_stock,
    get_related_items,
    get_stock_rows,
)

ROOT = Path(__file__).resolve().parents[1]
STATIC_SRC = ROOT / "src" / "stockpilot" / "static"
DOCS_DIR = ROOT / "docs"


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    data = load_sample_data()
    graph = build_knowledge_graph(data)
    chunks = load_document_chunks()
    llama_store = build_llama_index_graph(graph)

    bundle: dict = {
        "businesses": data.businesses,
        "items": data.items,
        "locations": data.locations,
        "summaries": {},
        "stock": {},
        "low_stock": {},
        "item_graphs": {},
        "item_related": {},
        "chunks": [
            {
                "chunk_id": c.chunk_id,
                "source": c.source,
                "chunk_index": c.chunk_index,
                "heading": c.heading,
                "text": c.text,
            }
            for c in chunks
        ],
        "precomputed_rag": {},
    }

    sample_queries = [
        "What is the stock of Breakfast Tea 100 bags at Main Shop and its low-stock threshold?",
        "Which items are low stock in Main Shop?",
        "Which items are explicitly used with Whole Bean Coffee 1 kg?",
        "What is the stock of Desk Lamp at Harbor Showroom?",
        "What does the PRD require a count operation to record?",
        "How are sample item relationships represented?",
        "Which items are low stock in Airport Kiosk?",
        "Which items are compatible or powered with USB-C Hub Dock?",
    ]

    for biz in data.businesses:
        bid = biz["business_id"]
        bundle["summaries"][bid] = get_business_summary(data, bid, graph)
        rows = get_stock_rows(data, bid, "")
        bundle["stock"][bid] = rows
        bundle["low_stock"][bid] = {
            "route": "deterministic_knowledge_graph",
            "bedrock_calls": 0,
            "results": get_low_stock(graph, bid, None),
        }
        bundle["item_graphs"][bid] = {}
        bundle["item_related"][bid] = {}
        seen_items = {r["item_id"] for r in rows}
        for iid in seen_items:
            bundle["item_graphs"][bid][iid] = get_item_neighborhood(graph, bid, iid)
            bundle["item_related"][bid][iid] = {
                "route": "knowledge_graph",
                "bedrock_calls": 0,
                "results": get_related_items(graph, bid, iid),
            }
        bundle["precomputed_rag"][bid] = {}
        for q in sample_queries:
            events: list[dict] = []
            payload = retrieve_graph_rag_context(
                q, bid, data, graph, llama_store, chunks, progress_callback=events.append
            )
            bundle["precomputed_rag"][bid][q.casefold()] = {"events": events, "payload": payload}

    (DOCS_DIR / "demo-data.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    shutil.copy2(STATIC_SRC / "app.css", DOCS_DIR / "app.css")
    shutil.copy2(STATIC_SRC / "app.js", DOCS_DIR / "app.js")
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    shim_js = """// GitHub Pages static API & SSE GraphRAG shim powered by Python-exported StockPilot graph bundle
(function () {
  let BUNDLE_PROMISE = null;
  function getBundle() {
    if (!BUNDLE_PROMISE) {
      BUNDLE_PROMISE = fetch('./demo-data.json').then((r) => r.json());
    }
    return BUNDLE_PROMISE;
  }

  const STOP = new Set(['a','an','and','are','at','be','by','for','from','how','i','in','is','it','of','on','or','the','to','was','what','when','where','which','with']);
  function tokenize(txt) {
    return (txt.toLowerCase().match(/[a-z0-9]+(?:-[a-z0-9]+)*/g) || []).filter((t) => !STOP.has(t) && t.length > 1);
  }

  function dynamicGraphRag(bundle, bid, query) {
    const qNorm = query.toLowerCase().trim();
    if (bundle.precomputed_rag[bid] && bundle.precomputed_rag[bid][qNorm]) {
      return bundle.precomputed_rag[bid][qNorm];
    }
    const qTokens = tokenize(query);
    const scoredChunks = bundle.chunks.map((c) => {
      const cToks = tokenize(c.heading + ' ' + c.text);
      const set = new Set(cToks);
      let hits = 0;
      for (const qt of qTokens) if (set.has(qt)) hits++;
      return { chunk: c, score: hits };
    }).filter((x) => x.score > 0).sort((a, b) => b.score - a.score).slice(0, 3);

    const sources = scoredChunks.map((x) => ({
      chunk_id: x.chunk.chunk_id,
      source: x.chunk.source,
      chunk_index: x.chunk.chunk_index,
      heading: x.chunk.heading,
      excerpt: x.chunk.text.slice(0, 260),
    }));

    const bizItems = bundle.items.filter((i) => i.business_id === bid);
    let matchedItems = bizItems.filter((i) => qNorm.includes(i.sku.toLowerCase()) || qNorm.includes(i.item_name.toLowerCase())).slice(0, 3);
    if (!matchedItems.length) {
      const qSet = new Set(qTokens);
      matchedItems = bizItems.filter((i) => qSet.has(i.category.toLowerCase())).slice(0, 3);
    }

    const bizLocs = bundle.locations.filter((l) => l.business_id === bid && (qNorm.includes(l.location_name.toLowerCase()) || qNorm.includes(l.location_id.toLowerCase())));
    const locSet = new Set(bizLocs.map((l) => l.location_id));
    const itemSet = new Set(matchedItems.map((i) => i.item_id));

    const allStock = bundle.stock[bid] || [];
    let stockFacts = [];
    if (qNorm.includes('low') && qNorm.includes('stock') && !matchedItems.length) {
      stockFacts = (bundle.low_stock[bid]?.results || []).filter((r) => !locSet.size || locSet.has(r.location_id)).slice(0, 10);
    } else if (itemSet.size) {
      stockFacts = allStock.filter((r) => itemSet.has(r.item_id) && (!locSet.size || locSet.has(r.location_id))).map((r) => ({
        ...r,
        threshold: r.low_stock_threshold ?? r.threshold,
      }));
    }

    let relatedItems = [];
    const primaryItem = matchedItems[0]?.item_id || stockFacts[0]?.item_id || null;
    if (primaryItem && bundle.item_related[bid]?.[primaryItem]) {
      relatedItems = bundle.item_related[bid][primaryItem].results.map((r) => ({ ...r, source_item_id: primaryItem }));
    }

    const graphNeighborhood = primaryItem ? (bundle.item_graphs[bid]?.[primaryItem] || null) : null;
    const hlNodes = new Set(primaryItem ? [`item:${primaryItem}`] : []);
    const hlEdges = [];
    if (primaryItem) {
      for (const f of stockFacts) {
        if (f.item_id === primaryItem) {
          const sn = `stock:${bid}:${primaryItem}:${f.location_id}`;
          const ln = `location:${f.location_id}`;
          hlNodes.add(sn); hlNodes.add(ln);
          hlEdges.push({ source: `item:${primaryItem}`, target: sn, relation: 'HAS_STOCK' });
          hlEdges.push({ source: sn, target: ln, relation: 'AT_LOCATION' });
        }
      }
      for (const rel of relatedItems) {
        hlNodes.add(`item:${rel.item_id}`);
        hlEdges.push({ source: `item:${primaryItem}`, target: `item:${rel.item_id}`, relation: rel.relationship_type });
      }
    }

    const events = [
      { type: 'progress', step_id: 'documents', label: 'Retrieve document passages', status: 'complete', progress: 25, detail: `Retrieved ${sources.length} source chunk(s).` },
      { type: 'progress', step_id: 'entities', label: 'Resolve workspace entities', status: 'complete', progress: 48, detail: `Resolved ${matchedItems.length} product(s) and ${bizLocs.length} location(s).` },
      { type: 'progress', step_id: 'stock', label: 'Read stock facts', status: 'complete', progress: 72, detail: `Matched ${stockFacts.length} scoped stock record(s).` },
      { type: 'progress', step_id: 'relationships', label: 'Traverse LlamaIndex graph', status: 'complete', progress: 90, detail: `Found ${relatedItems.length} related entity link(s).` },
      { type: 'progress', step_id: 'bedrock', label: 'Model generation', status: 'skipped', progress: 100, detail: 'Evidence-only mode: 0 LLM calls, 0 embedding calls.' },
    ];

    return {
      events,
      payload: {
        query,
        business_id: bid,
        bedrock_calls: 0,
        embedding_calls: 0,
        sources,
        stock_facts: stockFacts,
        related_items: relatedItems,
        graph_neighborhood: graphNeighborhood,
        graph_highlights: { nodes: [...hlNodes], edges: hlEdges },
        graph_message: primaryItem ? '' : 'No matching workspace item was resolved for graph projection.',
      },
    };
  }

  const origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const rawUrl = typeof input === 'string' ? input : input.url;
    const u = new URL(rawUrl, window.location.href);
    if (!u.pathname.includes('/api/')) {
      return origFetch(input, init);
    }
    const p = u.pathname.slice(u.pathname.indexOf('/api/'));
    const bundle = await getBundle();
    const jsonResp = (obj, status = 200) =>
      new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } });

    if (p === '/api/businesses') return jsonResp(bundle.businesses);

    let m = p.match(/^\\/api\\/summary\\/([^/]+)$/);
    if (m) return jsonResp(bundle.summaries[decodeURIComponent(m[1])]);

    m = p.match(/^\\/api\\/stock\\/([^/]+)$/);
    if (m) {
      const bid = decodeURIComponent(m[1]);
      const q = (u.searchParams.get('search') || '').trim().toLowerCase();
      let rows = bundle.stock[bid] || [];
      if (q) {
        rows = rows.filter((r) => r.item_name.toLowerCase().includes(q) || r.sku.toLowerCase().includes(q) || r.location_name.toLowerCase().includes(q));
      }
      return jsonResp(rows);
    }

    m = p.match(/^\\/api\\/low-stock\\/([^/]+)$/);
    if (m) return jsonResp(bundle.low_stock[decodeURIComponent(m[1])]);

    m = p.match(/^\\/api\\/items\\/([^/]+)\\/graph$/);
    if (m) {
      const iid = decodeURIComponent(m[1]);
      const bid = u.searchParams.get('business_id') || '';
      return jsonResp(bundle.item_graphs[bid]?.[iid] || { nodes: [], edges: [] });
    }

    m = p.match(/^\\/api\\/items\\/([^/]+)\\/related$/);
    if (m) {
      const iid = decodeURIComponent(m[1]);
      const bid = u.searchParams.get('business_id') || '';
      return jsonResp(bundle.item_related[bid]?.[iid] || { route: 'knowledge_graph', bedrock_calls: 0, results: [] });
    }

    if (p === '/api/graph-rag/stream') {
      const body = JSON.parse(init?.body || '{}');
      const { events, payload } = dynamicGraphRag(bundle, body.business_id, body.query || '');
      const allFrames = [
        { type: 'progress', step_id: 'graph_store', label: 'Prepare knowledge graph', status: 'complete', progress: 8, detail: 'The graph projection is ready.' },
        ...events,
        { type: 'result', payload },
      ];
      const encoder = new TextEncoder();
      const stream = new ReadableStream({
        async start(controller) {
          for (const ev of allFrames) {
            await new Promise((r) => setTimeout(r, 70));
            controller.enqueue(encoder.encode(`data: ${JSON.stringify(ev)}\\n\\n`));
          }
          controller.close();
        },
      });
      return new Response(stream, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
    }

    return jsonResp({ detail: 'Not found' }, 404);
  };
})();
"""
    (DOCS_DIR / "pages-shim.js").write_text(shim_js, encoding="utf-8")

    html = (STATIC_SRC / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/static/app.css"', 'href="./app.css"')
    html = html.replace(
        'src="/static/app.js"',
        'src="./pages-shim.js"></script>\n    <script src="./app.js"',
    )
    html = html.replace("LOCAL DEMO", "LIVE INTERACTIVE DEMO")
    html = html.replace("StockPilot | Local Inventory Graph Demo", "StockPilot | Inventory Knowledge Graph & GraphRAG Demo")
    (DOCS_DIR / "index.html").write_text(html, encoding="utf-8")
    print("Exported interactive GitHub Pages demo into:", DOCS_DIR)


if __name__ == "__main__":
    main()
