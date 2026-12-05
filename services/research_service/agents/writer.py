from typing import Any


def create_report(
    query: str,
    depth: str,
    provider: str,
    queries: list[str],
    sources: list[dict[str, Any]],
    findings: list[dict[str, Any]],
) -> tuple[str, str]:
    title = f'Research report: {query}'
    if not sources:
        summary = (
            'The configured search provider returned no sources. '
            'No factual conclusions are included in this report.'
        )
        findings_section = 'No source-backed findings are available.'
        references_section = 'No references were retrieved.'
    else:
        summary = (
            f'The {provider} provider returned {len(sources)} unique sources for this '
            f'{depth} research request. The report presents retrieved excerpts, not '
            'independently verified conclusions.'
        )
        items = []
        for finding in findings:
            citation = ', '.join(ref['label'] for ref in finding['source_references'])
            items.append(f"- {finding['content']} [{citation}]")
        findings_section = '\n\n'.join(items) or 'Retrieved sources contained no extractable text.'
        references_section = '\n'.join(
            f"[S{index}] [{source['title']}]({source['url']}) — {source['domain']}"
            for index, source in enumerate(sources, start=1)
        )

    content = f"""# {title}

## Executive Summary

{summary}

## Introduction

Research question: {query}

## Research Methodology

Search provider: {provider}. Research depth: {depth}. Search queries: {', '.join(queries)}.
Sources are retrieved from the configured provider and deduplicated by URL. Citation
checks ensure that excerpts refer to retrieved sources; they do not prove that a
source's claims are true.

## Detailed Findings

{findings_section}

## Analysis and Discussion

This MVP reports source excerpts with citations. It does not yet use an LLM to
synthesize or independently corroborate claims.

## Contradictions and Limitations

The workflow does not yet compare sources for contradictions or assess source
quality. Review the cited material before relying on any claim.

## Conclusion

{"No sourced conclusion can be drawn because the provider returned no sources." if not sources else f"The report collected {len(sources)} sources for follow-up review."}

## References

{references_section}
"""
    return title, content
