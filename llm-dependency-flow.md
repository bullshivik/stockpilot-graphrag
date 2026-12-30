# StockPilot LLM Dependency Flow

**Status:** Local stock and graph paths implemented; RAGFlow and Bedrock paths pending  
**Last updated:** 2026-11-04

## Use-Case View

```mermaid
flowchart LR
    classDef actor fill:transparent,stroke:transparent,color:#222

    subgraph HUMANS[Actors]
        direction TB
        USER["👤<br/>Owner / staff"]
        EVALUATOR["👤<br/>Product evaluator"]
    end

    subgraph SYSTEM[StockPilot question-answering system]
        direction TB
        ASK_STOCK([Ask an inventory question])
        STOCK_ANSWER([Business summary, stock search,<br/>and low-stock results without Bedrock])
        GRAPH_LOOKUP([Traverse related items and<br/>inspect item neighborhood])
        ASK_DOC([Ask a document question])
        RETRIEVE([Retrieve relevant passages])
        CITED_ANSWER([Return cited evidence<br/>without Bedrock generation])
        SYNTHESIZE([Synthesize an answer with Bedrock])
        ASK_MIXED([Ask a stock and policy question])
        EVALUATE([Compare baseline and candidate<br/>tokens, calls, and answer quality])
    end

    subgraph SERVICES[External services and data]
        direction TB
        STOCK_DATA[(Inventory source<br/>CSV now, PostgreSQL later)]
        KG[(Knowledge graph)]
        RAGFLOW[RAGFlow]
        BEDROCK[Amazon Bedrock]
    end

    USER --- ASK_STOCK
    USER --- ASK_DOC
    USER --- ASK_MIXED
    EVALUATOR --- EVALUATE

    ASK_STOCK -.->|<<include>>| STOCK_ANSWER
    STOCK_ANSWER --- STOCK_DATA
    GRAPH_LOOKUP -.->|<<extend>>| STOCK_ANSWER
    GRAPH_LOOKUP --- KG

    ASK_DOC -.->|<<include>>| RETRIEVE
    ASK_DOC -.->|<<include>>| CITED_ANSWER
    RETRIEVE --- RAGFLOW
    CITED_ANSWER --- RAGFLOW
    SYNTHESIZE -.->|<<extend>>| ASK_DOC
    SYNTHESIZE --- BEDROCK

    ASK_MIXED -.->|<<include>>| STOCK_ANSWER
    ASK_MIXED -.->|<<include>>| RETRIEVE
    ASK_MIXED -.->|<<extend>>| SYNTHESIZE

    EVALUATE -.->|<<include>>| STOCK_ANSWER
    EVALUATE -.->|<<include>>| CITED_ANSWER
    EVALUATE -.->|<<include>>| SYNTHESIZE

    class USER,EVALUATOR actor
```

[Workflow rules, measurements, decisions, and progress](llm-dependency-workflow.md)