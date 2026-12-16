# RAG: frequently asked questions

Questions a client or an interviewer is likely to ask about retrieval-augmented
generation. Each answer says what the three examples in this folder do today and what a
production system adds. The examples use the library handbook in `documents/library.md`,
which has 6 sections: Opening hours, Membership, Book loans, Lost books, Lost cards and
Study rooms.

Words used throughout:

- **Chunk**: one piece of a document that is indexed and retrieved on its own. Here, one
  handbook section.
- **Embedding**: a list of numbers that represents the meaning of a text. Texts with a
  similar meaning get similar lists. `nomic-embed-text` produces 768 numbers per chunk.
- **k**: how many chunks the retriever returns per question. All three examples use 2.

---

## How do you measure that retrieval works?

**Short answer.** Separately from the answer. First check that the right chunks come
back, then check that the answer uses them correctly.

**Retrieval.** Write a small test set: questions plus the section that answers each one.
Example: "How long can I keep a book?" → *Book loans*. Then measure:

- **Recall at k**: in how many questions the right section is among the k returned.
  With 10 questions and the right section found in 8 of them: 8 / 10 = 80%.
- **Rank of the first right section**: whether it comes first or second. A right
  section that always arrives second can be crowded out when k is reduced to 1.

**Answer.** For each answer, check that every claim appears in the retrieved passages
(*faithfulness*) and that the cited heading is one of them. A second model can do this
check (an *LLM judge*), compared now and then against a human review.

**In this folder.** The tests check that the agent called `search_library` and which
sections came back (`ToolMessage.artifact`). There is no test set with a score yet.

---

## When would you add a reranker?

**Short answer.** When the right chunk is retrieved but not near the top, or when you
need to pass fewer chunks to the model.

A **reranker** is a second, slower model that reads the question and each candidate
chunk together and puts them in a better order. The usual setup: the fast retriever
brings, say, 20 candidates, the reranker reorders them, and only the best 3 reach the
model.

**In this folder.** No reranker: 6 sections and k = 2 do not need one. With thousands of
chunks, a reranker is usually the cheapest improvement after hybrid search.

---

## How do you stop a user from seeing documents they are not allowed to see?

**Short answer.** Filter in the retrieval, before the text reaches the model. A prompt
that says "do not reveal X" is not a control.

**How.** Store who may read each chunk in its metadata (a role, a department, a client
ID). Every search adds a filter with the current user's permissions, so forbidden chunks
are never returned. Example: chunks tagged `role=underwriter` are filtered out for a
user whose role is `claims_adjuster`.

**In this folder.** The handbook is public, so there is no filter. `governed-decision-support`
in this repository filters by role in its retrieval.

---

## How do you reindex when a document changes?

**Short answer.** Give each chunk a stable ID, update only what changed and delete what
disappeared.

**In this folder.**

- *In memory*: everything is rebuilt on every launch.
- *Persisted*: `overwrite_existing=True` drops and rebuilds the table on every run.
- *Hybrid*: `ingest.py` uses the section heading as the ID, so running it again updates
  the same 6 sections instead of adding copies. A section removed from the handbook
  stays in the index, because nothing deletes it.

**In production.** Store a fingerprint (hash) of each chunk's text. On each run:
re-embed only chunks whose fingerprint changed, add new ones, delete those no longer in
the source. Keep the index version with each answer, so you can tell which version of a
document an answer came from.

---

## Why this chunking and not another one?

**Short answer.** Because the handbook is organised by headings, and each heading covers
one topic. `HierarchicalChunker` from Docling cuts at the headings, so each chunk is a
whole topic and keeps its heading as metadata, which the agent cites.

**Alternatives.**

- **Fixed size** (for example, every 500 characters): simple, but it can cut a rule in
  half.
- **Fixed size with overlap**: each chunk repeats the end of the previous one, so a rule
  cut at the border appears whole in one of them.
- **Semantic**: cut where the topic changes. More work, useful for long text without
  headings.

The choice is checked with the retrieval test set from the first question.

---

## Why hybrid search? When do keywords beat embeddings?

**Short answer.** Embeddings find texts with a similar meaning. Keyword search (BM25)
finds texts with the same words. Codes, IDs and names need the same words.

**Example from this folder.** "What does REF-2026-042 specify?" To an embedding,
`REF-2026-042` looks much like `REF-2026-043`, which is also in the hybrid handbook. BM25 matches the exact code. That is why
the hybrid example weights BM25 more: `weights=[0.4, 0.6]`.

---

## How are the two rankings merged?

**Short answer.** With *reciprocal rank fusion* (RRF). It looks only at each chunk's
position in each list, not at the scores, because the vector score and the BM25 score
are on different scales.

**How LangChain's `EnsembleRetriever` does it here.** Each list gives each chunk a
contribution: its weight divided by (60 + its position). The chunk with the largest total
goes first. Example with the weights of the hybrid example:

| Chunk | Vector list (weight 0.4) | BM25 list (weight 0.6) | Total |
| --- | --- | --- | --- |
| A | 1st: 0.4 / (60 + 1) = 0.00656 | 2nd: 0.6 / (60 + 2) = 0.00968 | 0.00656 + 0.00968 = 0.01624 |
| B | not returned | 1st: 0.6 / (60 + 1) = 0.00984 | 0.00984 |
| C | 2nd: 0.4 / (60 + 2) = 0.00645 | not returned | 0.00645 |

A goes first because both lists found it. B, found only by BM25, beats C, found only by
vectors, because BM25 has the larger weight.

---

## Why let the agent decide when to search (agentic RAG) instead of always searching?

**Short answer.** An agent can rewrite the query, search again or combine several
searches. The cost is that it may skip the search and answer from memory.

**In this folder.** `create_retriever_tool` gives the model a `search_library` tool, and
the prompt makes the search mandatory and asks for "I don't know." when the passages do
not answer. The tests check that the tool was called. For questions that always need the
documents, a fixed flow (always search, then answer) is simpler and more predictable.

---

## In-memory, pgvector or Elasticsearch: which one, and when?

| | In memory | PostgreSQL + pgvector | Elasticsearch |
| --- | --- | --- | --- |
| Survives a restart | No | Yes | Yes |
| Keyword search | No | Possible, with PostgreSQL full-text search | Yes, BM25 built in |
| Extra infrastructure | None | A database many teams already run | A search cluster |
| Good for | Tests and demos | Most business applications | Large collections and heavy keyword search |
