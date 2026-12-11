from ddgs import DDGS

def search_web(query: str, max_results: int = 5):
    results = DDGS().text(query, max_results=max_results)
    return [
        {"title": r.get("title", ""), "url": r.get("href", ""),
         "snippet": r.get("body", "")}
        for r in results
    ]
