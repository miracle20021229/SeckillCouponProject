def generate_answer(evidence):
    # Extractive answers cannot invent refund deadlines or unsupported business claims.
    if not evidence:
        return {"answer": "暂未找到可靠的政策依据，请联系商家。", "citations": []}
    citations = []
    paragraphs = []
    for item in evidence[:2]:
        content = item.get("content", "").strip()
        if not content:
            continue
        number = len(citations) + 1
        paragraphs.append(f"{content} [{number}]")
        citations.append(
            {
                "citation_id": item["chunk_id"],
                "title": item["title"],
                "quoted_excerpt": content,
                "source": item["document_id"],
            }
        )
    return {"answer": "\n\n".join(paragraphs) or "暂未找到可靠的政策依据。", "citations": citations}
