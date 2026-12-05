import json
import os
from pathlib import Path
from typing import Any

import httpx
import typer
from rich.console import Console

console = Console()
CONFIG_PATH = Path.home() / ".config" / "nexus-search" / "config.json"


def load_config() -> dict[str, str]:
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as exc:
        console.print(f"Invalid CLI config at {CONFIG_PATH}: {exc}", style="red")
        raise typer.Exit(1) from exc
    if not isinstance(config, dict):
        console.print(f"Invalid CLI config at {CONFIG_PATH}: expected a JSON object.", style="red")
        raise typer.Exit(1)
    return config


def save_config(config: dict[str, str]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    CONFIG_PATH.chmod(0o600)


def api_url() -> str:
    return os.getenv("NEXUS_API_URL", load_config().get("api_url", "http://localhost:8000")).rstrip("/")


def request(method: str, path: str, *, payload: dict[str, Any] | None = None, auth: bool = True) -> Any:
    config = load_config()
    headers = {}
    token = config.get("access_token")
    if auth and token:
        headers["Authorization"] = f"Bearer {token}"

    response = _send(method, path, payload, headers)
    if response.status_code == 401 and auth and config.get("refresh_token"):
        refreshed = _send(
            "POST",
            "/api/auth/refresh/",
            {"refresh": config["refresh_token"]},
            {},
        )
        if refreshed.is_error:
            console.print("Session expired. Run `nexus login` to sign in again.", style="red")
            raise typer.Exit(1)
        try:
            token = refreshed.json()["access"]
        except (ValueError, KeyError) as exc:
            console.print("Could not refresh the API token. Run `nexus login`.", style="red")
            raise typer.Exit(1) from exc
        config["access_token"] = token
        save_config(config)
        headers["Authorization"] = f"Bearer {token}"
        response = _send(method, path, payload, headers)

    if response.is_error:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text
        console.print(f"API error ({response.status_code}): {detail}", style="red", markup=False)
        raise typer.Exit(1)
    if not response.content:
        return None
    try:
        return response.json()
    except ValueError as exc:
        console.print(f"API returned invalid JSON: {exc}", style="red")
        raise typer.Exit(1) from exc


def _send(
    method: str,
    path: str,
    payload: dict[str, Any] | None,
    headers: dict[str, str],
) -> httpx.Response:
    try:
        response = httpx.request(
            method,
            f"{api_url()}{path}",
            json=payload,
            headers=headers,
            timeout=20.0,
        )
    except httpx.RequestError as exc:
        console.print(f"Could not reach NEXUS SEARCH at {api_url()}: {exc}", style="red")
        raise typer.Exit(1) from exc
    return response
