"""
Query builder: generates SearXNG search query variants from a user query.
"""
from __future__ import annotations


def build_queries(
    user_query: str,
    domains: list[str],
    expand: bool = True,
) -> list[dict]:
    """
    Generate search query variants for the given user query and domain list.

    Returns a list of dicts: {"query": str, "domain": str | None}

    Strategy:
    1. For each allowed domain, create a site:-prefixed variant.
    2. Optionally add a generic (un-prefixed) variant for broader discovery.
    3. If the query doesn't mention "for sale" / "buy", add a variant with those terms.
    """
    query = user_query.strip()
    variants: list[dict] = []
    seen: set[str] = set()

    # Domain-specific site: queries first (highest precision)
    for domain in domains:
        q = f"{query} site:{domain}"
        if q not in seen:
            seen.add(q)
            variants.append({"query": q, "domain": domain})

    # Generic query (no site: filter) — catches results SearXNG may have indexed
    # from other engines that didn't appear in the site: results
    if expand:
        if query not in seen:
            seen.add(query)
            variants.append({"query": query, "domain": None})

        # Add "for sale" expansion if missing
        q_lower = query.lower()
        if not any(k in q_lower for k in ("for sale", "buy", "sale")):
            expanded = f"{query} for sale"
            if expanded not in seen:
                seen.add(expanded)
                variants.append({"query": expanded, "domain": None})

    return variants
