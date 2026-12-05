from typing import Any

from research.models import ResearchFinding, ResearchJob, Source


def create_source_findings(
    job: ResearchJob,
    sources: list[Source],
) -> list[dict[str, Any]]:
    job.findings.all().delete()
    findings = []
    for index, source in enumerate(sources, start=1):
        excerpt = (source.extracted_content or source.snippet).strip()
        if not excerpt:
            continue
        finding = ResearchFinding.objects.create(
            research_job=job,
            content=excerpt[:3000],
            finding_type='source_excerpt',
            source_references=[{'label': f'S{index}', 'source_id': str(source.id)}],
            confidence=0.0,
        )
        findings.append({
            'content': finding.content,
            'source_references': finding.source_references,
        })
    return findings
