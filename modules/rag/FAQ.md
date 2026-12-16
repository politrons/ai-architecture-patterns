# RAG: FAQ

## How do you measure that retrieval works?

Measure retrieval and answers separately. For retrieval, write a test set of questions with the section that answers each one, such as "How long can I keep a book?" → *Book loans*. Recall at k is the share of questions whose right section is among the k returned chunks: 8 hits out of 10 questions is 8 / 10 = 80%. Also track the position of the right section, because a section that always comes second is lost if k drops to 1. For answers, check that every claim appears in the retrieved passages (faithfulness), with a second model as judge that you compare with human reviews from time to time. The tests in this folder check that `search_library` was called and which sections came back in `ToolMessage.artifact`.

## When would you add a reranker?

When the right chunk is retrieved but not near the top, or when fewer chunks should reach the model. A reranker is a slower model that reads the question and each candidate together and reorders them: the retriever brings 20 candidates and only the best 3 reach the model. With 6 sections and k = 2 this folder does not need one; with thousands of chunks it is usually the cheapest improvement after hybrid search.

## How do you stop a user from seeing documents they are not allowed to see?

Filter during retrieval, so forbidden text never reaches the model; an instruction in the prompt is not a control. Store who may read each chunk in its metadata and add the current user's permissions as a filter on every search. Chunks tagged `role=underwriter` never come back for a `claims_adjuster`. The handbook here is public; `governed-decision-support` filters by role.

## How do you reindex when a document changes?

Give each chunk a stable ID and a hash of its text. On each run, embed again only the chunks whose hash changed, add new ones and delete those no longer in the source. Store the index version with each answer to know which document version it came from. In this folder, the in-memory store is rebuilt on every launch, pgvector rebuilds its table (`overwrite_existing=True`), and the hybrid `ingest.py` uses the heading as ID, so it updates sections in place but never deletes a removed one.

## Why this chunking and not another one?

The handbook is organised by headings, one topic each. Docling's `HierarchicalChunker` cuts at the headings, so each chunk holds one whole topic and keeps its heading as metadata for the citation. Fixed-size chunks (for example, every 500 characters) can cut a rule in half; overlap repeats the end of the previous chunk to reduce that; semantic chunking cuts where the topic changes and suits long text without headings. Validate the choice with the retrieval test set.

## Why hybrid search? When do keywords beat embeddings?

Embeddings find text with a similar meaning; BM25 keyword search finds text with the same words. Codes, IDs and names need the same words. To an embedding, `REF-2026-042` looks almost like `REF-2026-043`, which is also in the hybrid handbook, while BM25 matches the exact code. That is why the hybrid example gives BM25 the larger weight: `weights=[0.4, 0.6]`.

## How are the two rankings merged?

With reciprocal rank fusion (RRF), which uses only each chunk's position in each list, because vector and BM25 scores are on different scales. In LangChain's `EnsembleRetriever`, each list adds its weight divided by (60 + position), and the largest total goes first:

| Chunk | Vector list (weight 0.4) | BM25 list (weight 0.6) | Total |
| --- | --- | --- | --- |
| A | 1st: 0.4 / (60 + 1) = 0.00656 | 2nd: 0.6 / (60 + 2) = 0.00968 | 0.00656 + 0.00968 = 0.01624 |
| B | not returned | 1st: 0.6 / (60 + 1) = 0.00984 | 0.00984 |
| C | 2nd: 0.4 / (60 + 2) = 0.00645 | not returned | 0.00645 |

A wins because both lists found it. B beats C because BM25 has the larger weight.

## Why let the agent decide when to search instead of always searching?

An agent can rewrite the query, search again or combine searches; the risk is that it skips the search and answers from memory. Here `create_retriever_tool` exposes `search_library`, the prompt makes the search mandatory and requires "I don't know." when the passages do not answer, and the tests check the tool call. When every question needs the documents, a fixed flow (search, then answer) is simpler and more predictable.

## In-memory, pgvector or Elasticsearch: which one, and when?

| | In memory | PostgreSQL + pgvector | Elasticsearch |
| --- | --- | --- | --- |
| Survives a restart | No | Yes | Yes |
| Keyword search | No | Possible, with PostgreSQL full-text search | Yes, BM25 built in |
| Extra infrastructure | None | A database many teams already run | A search cluster |
| Good for | Tests and demos | Most business applications | Large collections and heavy keyword search |
