import webbrowser
from typing import Optional

import typer
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from .client import api_url, console, load_config, request, save_config

app = typer.Typer(help="NEXUS SEARCH command-line client.", no_args_is_help=True)


@app.command()
def health() -> None:
    """Check that the API Gateway is reachable."""
    result = request("GET", "/api/health/", auth=False)
    console.print(f"API status: {result['status']} ({api_url()})")


@app.command()
def register(
    username: str = typer.Option(..., prompt=True),
    email: str = typer.Option(..., prompt=True),
) -> None:
    """Create an account and sign in."""
    password = typer.prompt("Password", hide_input=True, confirmation_prompt=True)
    request(
        "POST",
        "/api/auth/register/",
        payload={"username": username, "email": email, "password": password},
        auth=False,
    )
    _login(username, password)


@app.command()
def login(username: str = typer.Option(..., prompt=True)) -> None:
    """Sign in and save the API token locally."""
    password = typer.prompt("Password", hide_input=True)
    _login(username, password)


def _login(username: str, password: str) -> None:
    result = request(
        "POST",
        "/api/auth/login/",
        payload={"username": username, "password": password},
        auth=False,
    )
    config = load_config()
    config["api_url"] = api_url()
    config["access_token"] = result["access"]
    config["refresh_token"] = result["refresh"]
    save_config(config)
    console.print(f"Signed in as {username}.")


@app.command()
def logout() -> None:
    """Remove the locally saved API token."""
    config = load_config()
    config.pop("access_token", None)
    save_config(config)
    console.print("Local token removed.")


@app.command()
def research(
    question_parts: Optional[list[str]] = typer.Argument(
        None,
        help="Question to research; quote it or enter multiple words.",
    ),
    depth: str = typer.Option("standard", help="Research depth: quick, standard, or deep."),
) -> None:
    """Submit a research question."""
    question = " ".join(question_parts or [])
    question = question or typer.prompt("Research question")
    if not question.strip():
        raise typer.BadParameter("The research question cannot be empty.")
    if depth not in {"quick", "standard", "deep"}:
        raise typer.BadParameter("Depth must be quick, standard, or deep.")
    result = request(
        "POST",
        "/api/research/",
        payload={"query": question.strip(), "depth": depth},
    )
    console.print(f"Research job: {result['id']}")
    console.print(f"Status: {result['status']} ({result['progress']}%)")
    console.print(f"Track progress with: nexus progress {result['id']}")


@app.command("list")
def list_research() -> None:
    """List your research jobs."""
    jobs = request("GET", "/api/research/")
    table = Table("ID", "Status", "Depth", "Question")
    for job in jobs:
        table.add_row(str(job["id"]), job["status"], job["depth"], job["query"])
    console.print(table)


@app.command()
def status(research_id: str = typer.Argument(..., help="Research job UUID.")) -> None:
    """Show a research job."""
    console.print(request("GET", f"/api/research/{research_id}/"))


@app.command()
def progress(research_id: str = typer.Argument(..., help="Research job UUID.")) -> None:
    """Show job progress."""
    console.print(request("GET", f"/api/research/{research_id}/progress/"))


def display_report(report_data: dict, output_console=console) -> None:
    """Render a report and its references for terminal reading."""
    title = report_data.get("title", "Research report")
    markdown = report_data.get("content_markdown", "")
    output_console.print(Panel(Markdown(markdown), title=title, border_style="cyan"))

    sources = report_data.get("sources", [])
    if not sources:
        output_console.print(
            Panel(
                "No web sources were retrieved. Set SEARCH_PROVIDER=tavily and configure "
                "TAVILY_API_KEY to search the web.",
                title="Sources",
                border_style="yellow",
            )
        )
        return

    table = Table("Ref", "Title", "Domain", "URL", show_lines=True)
    for source in sources:
        table.add_row(
            str(source.get("label", "")),
            str(source.get("title", "")),
            str(source.get("domain", "")),
            str(source.get("url", "")),
        )
    output_console.print(table)


def _show_report(research_id: str) -> None:
    report_data = request("GET", f"/api/research/{research_id}/report/")
    display_report(report_data)


@app.command()
def report(research_id: str = typer.Argument(..., help="Research job UUID.")) -> None:
    """Display a formatted research report."""
    _show_report(research_id)


@app.command()
def result(research_id: str = typer.Argument(..., help="Research job UUID.")) -> None:
    """Display search results and citations in a readable format."""
    _show_report(research_id)


@app.command("open")
def open_gui(
    research_id: Optional[str] = typer.Argument(None, help="Research job UUID to open (optional)."),
) -> None:
    """Open the NEXUS SEARCH web app in your browser."""
    url = f"{api_url()}/"
    if research_id:
        url = f"{url}research/{research_id}/"
    console.print(f"Opening {url}")
    if not webbrowser.open(url):
        console.print("Could not open a browser. Visit the URL above.", style="yellow")


@app.command()
def cancel(
    research_id: str = typer.Argument(..., help="Research job UUID."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Cancel without confirmation."),
) -> None:
    """Cancel a research job."""
    if not yes:
        typer.confirm(f"Cancel research job {research_id}?", abort=True)
    console.print(request("POST", f"/api/research/{research_id}/cancel/", payload={}))
