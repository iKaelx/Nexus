from typing import Any


def validate_citations(
    findings: list[dict[str, Any]],
    sources: list[dict[str, Any]],
) -> None:
    source_ids = {source['id'] for source in sources}
    for finding in findings:
        references = finding.get('source_references', [])
        if not references:
            raise ValueError('A research finding has no source citation.')
        if any(reference.get('source_id') not in source_ids for reference in references):
            raise ValueError('A research finding cites a source that was not retrieved.')
