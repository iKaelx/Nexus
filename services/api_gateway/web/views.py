from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST

from .forms import DEPTH_OPTIONS, RegisterForm, ResearchForm
from .report_render import render_markdown
from .research_client import TERMINAL_STATUSES, ResearchClient, ResearchServiceError

# The research pipeline, in order: (status, name, what happens, progress when it starts).
PIPELINE = (
    ('PLANNING', 'Plan', 'Turning your question into search queries.', 10),
    ('SEARCHING', 'Search', 'Finding sources on the web.', 30),
    ('ANALYZING', 'Read', 'Pulling the relevant excerpts from each source.', 60),
    ('VERIFYING', 'Check', 'Making sure every excerpt points to a real source.', 75),
    ('WRITING', 'Write', 'Putting the cited report together.', 90),
)
PHASE_INDEX = {status: index for index, (status, *_rest) in enumerate(PIPELINE)}

STATUS_LABELS = {
    'PENDING': 'Queued',
    'PLANNING': 'In progress',
    'SEARCHING': 'In progress',
    'ANALYZING': 'In progress',
    'VERIFYING': 'In progress',
    'WRITING': 'In progress',
    'COMPLETED': 'Ready',
    'FAILED': 'Failed',
    'CANCELLED': 'Cancelled',
}

LIBRARY_FILTERS = (
    ('all', 'All'),
    ('active', 'In progress'),
    ('completed', 'Ready'),
    ('stopped', 'Failed or cancelled'),
)


def _prepare(job: dict) -> dict:
    """Add the display fields templates need to a job from the API."""
    job = dict(job)
    for field in ('created_at', 'started_at', 'completed_at'):
        value = job.get(field)
        job[field] = parse_datetime(value) if isinstance(value, str) else value
    status = job.get('status', '')
    job['is_active'] = status not in TERMINAL_STATUSES
    job['status_label'] = STATUS_LABELS.get(status, status.capitalize())
    job['status_class'] = (
        'active' if job['is_active'] else {'COMPLETED': 'ready'}.get(status, 'stopped')
    )
    # Colour only: failed stands out from cancelled, but both count as stopped.
    job['status_tone'] = 'failed' if status == 'FAILED' else job['status_class']
    return job


def _pipeline_steps(job: dict) -> list[dict]:
    status, progress = job['status'], job.get('progress') or 0
    if status == 'COMPLETED':
        current, state = len(PIPELINE), None
    elif status in PHASE_INDEX:
        current, state = PHASE_INDEX[status], 'current'
    elif status in ('FAILED', 'CANCELLED'):
        # The API doesn't record where a job stopped; progress tells us.
        reached = [index for index, step in enumerate(PIPELINE) if progress >= step[3]]
        current, state = (reached[-1] if reached else 0), 'stopped'
    else:  # PENDING
        current, state = -1, None

    steps = []
    for index, (_status, name, description, _start) in enumerate(PIPELINE):
        if index < current:
            step_state = 'done'
        elif index == current:
            step_state = state
        else:
            step_state = 'upcoming'
        steps.append({'number': index + 1, 'name': name, 'description': description, 'state': step_state})
    return steps


def _safe_href(url) -> str:
    url = str(url or '')
    return url if url.lower().startswith(('http://', 'https://')) else ''


def register(request):
    if request.user.is_authenticated:
        return redirect('web:new_research')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Welcome, {user.username}. Ask your first question.')
        return redirect('web:new_research')
    return render(request, 'registration/register.html', {'form': form})


@login_required
def new_research(request):
    client = ResearchClient(request.user)
    initial = {'query': request.GET.get('q', '')[:1000], 'depth': request.GET.get('depth', 'standard')}
    form = ResearchForm(request.POST or None, initial=initial)

    if request.method == 'POST' and form.is_valid():
        try:
            job = client.create_job(form.cleaned_data['query'], form.cleaned_data['depth'])
        except ResearchServiceError as exc:
            messages.error(request, f'Research could not start. {exc}')
        else:
            return redirect('web:research_detail', research_id=job['id'])

    try:
        recent = [_prepare(job) for job in client.list_jobs()[:3]]
    except ResearchServiceError:
        recent = []

    selected_depth = form['depth'].value() or 'standard'
    return render(request, 'web/new_research.html', {
        'form': form,
        'depth_options': DEPTH_OPTIONS,
        'selected_depth': selected_depth,
        'recent': recent,
        'nav': 'new',
    })


@login_required
def library(request):
    show = request.GET.get('show', 'all')
    if show not in dict(LIBRARY_FILTERS):
        show = 'all'
    search = request.GET.get('q', '').strip()

    jobs, service_error = [], None
    try:
        jobs = [_prepare(job) for job in ResearchClient(request.user).list_jobs()]
    except ResearchServiceError as exc:
        service_error = str(exc)

    counts = {
        'all': len(jobs),
        'active': sum(job['status_class'] == 'active' for job in jobs),
        'completed': sum(job['status_class'] == 'ready' for job in jobs),
        'stopped': sum(job['status_class'] == 'stopped' for job in jobs),
    }
    visible = jobs
    if show != 'all':
        wanted = {'active': 'active', 'completed': 'ready', 'stopped': 'stopped'}[show]
        visible = [job for job in visible if job['status_class'] == wanted]
    if search:
        visible = [job for job in visible if search.lower() in job.get('query', '').lower()]

    return render(request, 'web/library.html', {
        'jobs': visible,
        'total': len(jobs),
        'filters': [(key, label, counts[key]) for key, label in LIBRARY_FILTERS],
        'show': show,
        'search': search,
        'service_error': service_error,
        'has_active_jobs': counts['active'] > 0,
        'nav': 'library',
    })


@login_required
def research_detail(request, research_id):
    client = ResearchClient(request.user)
    try:
        job = _prepare(client.get_job(research_id))
    except ResearchServiceError as exc:
        if exc.status_code == 404:
            raise Http404('Research not found.') from exc
        return render(request, 'web/research_unavailable.html', {
            'service_error': str(exc), 'nav': 'library',
        }, status=503)

    completed = job['status'] == 'COMPLETED'
    tab = request.GET.get('tab') or ('report' if completed else 'progress')
    if tab not in ('progress', 'report', 'sources') or (tab != 'progress' and not completed):
        tab = 'progress'

    context = {
        'job': job,
        'tab': tab,
        'steps': _pipeline_steps(job),
        'nav': 'library',
        'report': None,
        'sources': [],
    }

    if completed:
        try:
            report = client.get_report(research_id)
        except ResearchServiceError as exc:
            context['report_error'] = str(exc)
        else:
            toc: list = []
            context['report'] = report
            context['report_html'] = render_markdown(
                report.get('content_markdown', ''),
                skip_title=True,
                toc=toc,
                cite_href='?tab=sources#',
            )
            context['toc'] = toc
            context['sources'] = [
                {**source, 'href': _safe_href(source.get('url'))}
                for source in report.get('sources') or []
            ]

    return render(request, 'web/research_detail.html', context)


@login_required
def research_progress(request, research_id):
    """JSON used by the research page to follow progress without reloading."""
    try:
        data = ResearchClient(request.user).get_progress(research_id)
    except ResearchServiceError as exc:
        return JsonResponse({'detail': str(exc)}, status=exc.status_code or 503)
    data['is_active'] = data.get('status') not in TERMINAL_STATUSES
    return JsonResponse(data)


@login_required
@require_POST
def research_cancel(request, research_id):
    try:
        ResearchClient(request.user).cancel_job(research_id)
    except ResearchServiceError as exc:
        if exc.status_code == 404:
            raise Http404('Research not found.') from exc
        messages.error(request, f'Research could not be cancelled. {exc}')
    else:
        messages.info(request, 'Research cancelled.')
    return redirect('web:research_detail', research_id=research_id)
