# Long tasks: sub-agents vs. one answer

Last run: **2026-12-26 21:05** · model `qwen3-vl:8b-instruct` · 8 tasks, 56 expected facts. To run: `python -m degerlendirme.gorev`.

| Measure | Sub-agents | One answer |
|---|---|---|
| Coverage: expected facts found | 98.2% | 73.2% |
| Faithfulness: sentences supported by their sources | 100.0% (67) | 92.9% (56) |
| Average time | 27.4 s | 4.4 s |

Unsupported findings dropped before the report: 3. Sub-agent reports are judged against the checked findings, single answers against the retrieved passages, so the two faithfulness numbers are not strictly comparable. The set is small and written by an AI model; the judge is the same local model.

| Task | Sub-agents | One answer | Missed by sub-agents |
|---|---|---|---|
| kiralar | 10/10 | 10/10 | – |
| tarihler | 5/6 | 3/6 | ayın 5 |
| proje | 9/9 | 8/9 | – |
| odemeler | 8/8 | 8/8 | – |
| okul | 9/9 | 5/9 | – |
| kisiler | 8/8 | 1/8 | – |
| saglik-butce | 6/6 | 6/6 | – |
| olmayan | empty, correct | empty, correct | – |
