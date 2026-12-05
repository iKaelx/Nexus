from typing import Any, TypedDict

import httpx
from django.conf import settings
from django.utils import timezone
from langgraph.graph import END, StateGraph

from agents.analyst import create_source_findings
from agents.fact_checker import validate_citations
from agents.planner import create_search_plan
from agents.researcher import search_sources
from agents.writer import create_report
from research.models import ResearchJob, ResearchSubtask, Source


class ResearchState(TypedDict, total=False):
    job_id: str
    query: str
    depth: str
    search_queries: list[str]
    provider: str
    sources: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    report: dict[str, str]


class ResearchCancelled(Exception):
    pass


def _set_phase(job_id: str, status: str, progress: int) -> ResearchJob:
    job = ResearchJob.objects.get(id=job_id)
    if job.status == ResearchJob.Status.CANCELLED:
        raise ResearchCancelled()
    if job.started_at is None:
        job.started_at = timezone.now()
    job.status = status
    job.progress = progress
    job.save(update_fields=('status', 'progress', 'started_at'))
    return job


def build_research_graph():
    def planner_node(state: ResearchState) -> ResearchState:
        job = _set_phase(state['job_id'], ResearchJob.Status.PLANNING, 10)
        queries = create_search_plan(state['query'], state['depth'])
        if not job.subtasks.exists():
            ResearchSubtask.objects.bulk_create([
                ResearchSubtask(
                    research_job=job,
                    title=query[:300],
                    description='Search this aspect of the research question.',
                    assigned_agent='researcher',
                )
                for query in queries
            ])
        return {'search_queries': queries}

    def researcher_node(state: ResearchState) -> ResearchState:
        job = _set_phase(state['job_id'], ResearchJob.Status.SEARCHING, 30)
        provider, results = search_sources(state['search_queries'])
        sources = []
        for result in results:
            source, _ = Source.objects.get_or_create(
                research_job=job,
                url=result['url'],
                defaults={
                    'title': result['title'][:500],
                    'domain': result['domain'][:255],
                    'snippet': result.get('snippet') or '',
                    'extracted_content': result.get('content') or '',
                },
            )
            sources.append({
                'id': str(source.id),
                'title': source.title,
                'url': source.url,
                'domain': source.domain,
                'snippet': source.snippet,
                'content': source.extracted_content,
            })
        job.subtasks.update(status=ResearchSubtask.Status.COMPLETED)
        return {'provider': provider, 'sources': sources}

    def analyst_node(state: ResearchState) -> ResearchState:
        job = _set_phase(state['job_id'], ResearchJob.Status.ANALYZING, 60)
        sources = list(job.sources.order_by('retrieved_at', 'id'))
        findings = create_source_findings(job, sources)
        return {'findings': findings}

    def fact_checker_node(state: ResearchState) -> ResearchState:
        _set_phase(state['job_id'], ResearchJob.Status.VERIFYING, 75)
        validate_citations(state.get('findings', []), state.get('sources', []))
        return {}

    def writer_node(state: ResearchState) -> ResearchState:
        job = _set_phase(state['job_id'], ResearchJob.Status.WRITING, 90)
        title, markdown = create_report(
            state['query'],
            state['depth'],
            state['provider'],
            state['search_queries'],
            state.get('sources', []),
            state.get('findings', []),
        )
        source_records = [
            {
                'label': f'S{index}',
                'title': source['title'],
                'url': source['url'],
                'domain': source['domain'],
            }
            for index, source in enumerate(state.get('sources', []), start=1)
        ]
        response = httpx.post(
            f'{settings.REPORT_SERVICE_URL}/api/reports/',
            json={
                'research_id': str(job.id),
                'title': title,
                'executive_summary': markdown.split('## Executive Summary\n\n', 1)[1].split('\n\n## ', 1)[0],
                'content_markdown': markdown,
                'sources': source_records,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        return {'report': {'title': title, 'content_markdown': markdown}}

    graph = StateGraph(ResearchState)
    graph.add_node('planner', planner_node)
    graph.add_node('researcher', researcher_node)
    graph.add_node('analyst', analyst_node)
    graph.add_node('fact_checker', fact_checker_node)
    graph.add_node('writer', writer_node)
    graph.set_entry_point('planner')
    graph.add_edge('planner', 'researcher')
    graph.add_edge('researcher', 'analyst')
    graph.add_edge('analyst', 'fact_checker')
    graph.add_edge('fact_checker', 'writer')
    graph.add_edge('writer', END)
    return graph.compile()
