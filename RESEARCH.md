
# Research note

## 1. Chunking: how I split the handbook

| Option | How it works | Good for | Problem I found |
| --- | --- | --- | --- |
| By section heading | Split the handbook using numbered policy headings such as 2.1, 3.2 and 5.1. | HR policies because each section contains a specific rule. | Some sections contain multiple related rules or references to other sections. |
| Fixed size (N words) with overlap | Split the text into equal-sized word groups, with some repeated words between chunks. | Large documents without clear headings. | Can split a policy rule or table across chunks, separating important information. |
| Paragraph-based | Split the handbook at paragraph boundaries. | Documents with meaningful paragraphs. | Related paragraphs may become separated from their section numbers and headings. |

**I chose:** Section-heading-based chunking.

**Because:** The employee handbook already has numbered sections. Keeping each policy section together helps the assistant retrieve the correct rule and cite its section number in the answer.

## 2. Retrieval: how I find the right section

| Option | How it works | Good for | Problem I found |
| --- | --- | --- | --- |
| Keyword (BM25) | Finds relevant sections based on matching words and their importance. | Exact policy terms, section numbers, leave types and allowance names. | May miss questions that use different words from the handbook. |
| Vector search (embeddings) | Converts text and questions into numerical vectors and compares their meaning. | Questions phrased differently from the original policy. | Requires an embedding model and may retrieve semantically similar but incorrect policies. |
| Hybrid | Combines keyword matching and vector similarity. | Documents with both exact policy terms and varied question wording. | More complex to implement and tune. |

**I chose:** Keyword-based retrieval with policy-section matching and question-specific handling.

**Because:** It is lightweight, works locally, and does not require an external embedding service. I also added special handling for common HR topics and policy references to improve section selection.

## 3. Stopping made-up answers

The assistant uses the handbook as its source of truth.

- It retrieves relevant handbook sections before generating an answer.
- If the information is not covered or the retrieved information is insufficient, it asks the employee to contact HR instead of guessing.
- It uses section numbers to make answers traceable to the original policy.
- It handles known policy exceptions and cross-references explicitly.
- It prioritizes current policy sections over outdated or superseded appendix content.
- For example, the old WFH policy in Appendix A.1 is superseded by the current WFH policy in Section 5.1.
- It handles questions that combine multiple conditions, such as earned leave during probation or notice period.
- Tests check that unsupported questions do not receive invented policy details.

## 4. My test set and my accuracy

My test set is in `tests/test_custom_evaluation.py`.

It contains 30 custom evaluation questions. The tests cover policy facts, differently phrased questions, calculations, multi-condition questions and unsupported questions.

| Measure | Result |
| --- | --- |
| Questions in my test set | 30 |
| Custom evaluation tests passed | 30 / 30 |
| Right fact | To be measured separately |
| Right section | To be measured separately |
| Not covered: said "ask HR" | To be measured separately |
| Covered, but said "ask HR" by mistake | To be measured separately |

**The questions it gets wrong, and why:**

The custom evaluation currently passes all 30 checks. Further manual evaluation can help identify issues involving ambiguous wording, multiple policy conditions and questions that require more than one handbook section.

**What I would try next:**

- Add more real-world employee questions and different ways of phrasing them.
- Test questions involving multiple policy sections.
- Improve retrieval for synonyms and related terms.
- Explore hybrid keyword and vector retrieval.
- Add more tests for outdated policies and unsupported questions.
- Evaluate factual correctness and section accuracy separately.

## References

- Tarangini Softworks Employee Handbook v7.2 (project-provided handbook).
- Python `re` documentation: https://docs.python.org/3/library/re.html
- Pytest documentation: https://docs.pytest.org/
- BM25 overview: https://en.wikipedia.org/wiki/Okapi_BM25
