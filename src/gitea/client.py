"""Gitea API client for issue and label operations."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from src.config import Config


class GiteaClient:
    """Thin client for Gitea issue operations."""

    def __init__(self, config: Config):
        self._config = config
        self._base = config.gitea_base_url.rstrip("/")
        self._token = config.gitea_token
        self._owner = config.gitea_owner
        self._repo = config.gitea_repo
        self._headers = {
            "Authorization": f"token {self._token}",
            "Content-Type": "application/json",
        }

    # --- Internal helpers ---

    def _repo_path(self, *parts: str) -> str:
        return f"{self._base}/api/v1/repos/{self._owner}/{self._repo}" + ("/" + "/".join(parts) if parts else "")

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Any:
        async with httpx.AsyncClient() as client:
            resp = await client.request(
                method, path, headers=self._headers, params=params, json=json
            )
        resp.raise_for_status()
        return resp.json()

    async def _request_with_backoff(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        backoff: int = 60,
        max_backoff: int = 300,
    ) -> Any:
        current_backoff = backoff
        while True:
            try:
                return await self._request(method, path, params=params, json=json)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (429, 500, 502, 503):
                    time.sleep(current_backoff)
                    current_backoff = min(current_backoff * 2, max_backoff)
                    continue
                raise

    # --- Issue operations ---

    async def list_issues(
        self,
        *,
        state: str = "open",
        labels: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 50,
    ) -> List[Dict[str, Any]]:
        """List issues matching filters."""
        params: Dict[str, Any] = {"state": state, "page": page, "per_page": per_page}
        if labels:
            params["labels"] = [str(l) for l in labels]
        result: List[Dict[str, Any]] = []
        page_num = 1
        while True:
            params["page"] = page_num
            page_data = await self._request_with_backoff(
                "GET", self._repo_path("issues"), params=params
            )
            if not page_data:
                break
            result.extend(page_data)
            if len(page_data) < per_page:
                break
            page_num += 1
        return result

    async def get_issue(self, issue_number: int) -> Dict[str, Any]:
        """Get a single issue by number."""
        return await self._request_with_backoff(
            "GET", self._repo_path("issues", str(issue_number))
        )

    async def get_issue_labels(self, issue_number: int) -> List[Dict[str, Any]]:
        """Get all labels on an issue."""
        return await self._request_with_backoff(
            "GET", self._repo_path("issues", str(issue_number), "labels")
        )

    async def replace_issue_labels(
        self, issue_number: int, labels: List[str]
    ) -> List[Dict[str, Any]]:
        """Replace all labels on an issue."""
        return await self._request_with_backoff(
            "PUT",
            self._repo_path("issues", str(issue_number), "labels"),
            json={"labels": labels},
        )

    async def set_single_label(self, issue_number: int, label_name: str) -> List[Dict[str, Any]]:
        """Set a single label on an issue (replaces all existing labels)."""
        return await self.replace_issue_labels(issue_number, [label_name])

    # --- Label operations ---

    async def get_label_id_for_name(self, name: str) -> Optional[int]:
        """Find label ID by name among repo labels."""
        labels = await self._request_with_backoff(
            "GET", self._repo_path("labels")
        )
        for lbl in labels:
            if lbl.get("name") == name:
                return lbl.get("id")
        return None

    # --- Issue label mutation helper ---

    async def transition_label(
        self, issue_number: int, target_label: str, preserve_non_agent_labels: bool = True
    ) -> List[Dict[str, Any]]:
        """Transition an issue to a new agent:* label.

        Reads current labels, removes existing agent:* labels, adds target,
        and writes back.
        """
        import re

        agent_prefix = "agent:"
        labels = await self.get_issue_labels(issue_number)
        current_names = [lbl["name"] for lbl in labels]

        # Remove existing agent:* labels
        new_names = [name for name in current_names if not name.startswith(agent_prefix)]
        new_names.append(target_label)

        if not preserve_non_agent_labels:
            new_names = [target_label]

        return await self.replace_issue_labels(issue_number, new_names)
