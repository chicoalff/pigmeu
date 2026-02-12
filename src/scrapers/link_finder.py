from __future__ import annotations


def normalize_links(links: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for link in links:
        candidate = (link or "").strip()
        if not candidate:
            continue
        if candidate in seen:
            continue
        seen.add(candidate)
        normalized.append(candidate)
    return normalized


def collect_submission_links(submission: dict) -> list[str]:
    candidates: list[str] = []
    for field_name in ("goodreads_url", "author_site"):
        value = submission.get(field_name)
        if value:
            candidates.append(str(value))
    for link in submission.get("other_links", []):
        if link:
            candidates.append(str(link))
    return normalize_links(candidates)
