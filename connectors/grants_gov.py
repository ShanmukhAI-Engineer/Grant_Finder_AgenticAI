from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import os

import httpx

from utils.grant_finder import Grant

def _normalize_amount(val: Any) -> Optional[int]:
    try:
        if val is None:
            return None
        if isinstance(val, (int, float)):
            return int(val)
        s = str(val).replace(",", "").strip()
        if not s:
            return None
        return int(float(s))
    except Exception:
        return None


def _iso_date(s: Any) -> Optional[str]:
    if not s:
        return None
    try:
        # Many APIs return YYYY-MM-DD, ensure it's a valid date
        datetime.fromisoformat(str(s))
        return str(s)
    except Exception:
        return None


class GrantsGovConnector:
    """Minimal Grants.gov v2 search connector.

    If GRANTS_GOV_API_KEY is present, uses the v2 POST search endpoint.
    Otherwise returns an empty list (or can be extended to RSS fallback).
    """

    BASE_URL = "https://api.grants.gov/v2/opportunities/search"

    def __init__(self, api_key: Optional[str] | None = None, timeout: float = 20.0):
        self.api_key = api_key or os.getenv("GRANTS_GOV_API_KEY")
        self.timeout = timeout

    def search(self, query: Dict[str, Any], limit: int = 50) -> List[Grant]:
        if not self.api_key:
            # No key: return empty result with guidance; UI should prompt user.
            return []

        headers = {"X-Api-Key": self.api_key}
        # Map our query to Grants.gov payload
        payload: Dict[str, Any] = {
            "startRecordNum": 1,
            "sortBy": "openDate|desc",
            "oppStatuses": query.get("statuses") or ["posted", "forecasted"],
            "rows": min(limit, 100),
        }
        # Keywords
        if kw := query.get("keywords"):
            payload["keyword"] = kw
        # Date window
        if query.get("posted_within_days"):
            # Grants.gov supports date ranges; keep it simple and let API sort by open date
            pass
        # Amounts
        if (amin := query.get("amount_min")) is not None:
            payload["awardCeiling"] = int(amin)
        if (amax := query.get("amount_max")) is not None:
            payload["awardFloor"] = int(amax)
        # Agencies include/exclude
        if ag := query.get("agencies_include"):
            payload["agencies"] = ag

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(self.BASE_URL, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception:
            return []

        items = data.get("opportunities", []) if isinstance(data, dict) else []
        grants: List[Grant] = []
        for it in items:
            try:
                grants.append(
                    Grant(
                        id=str(it.get("opportunityId") or it.get("id") or ""),
                        title=str(it.get("title") or it.get("opportunityTitle") or "(Untitled)"),
                        source="Grants.gov",
                        link=str(it.get("opportunityLink") or it.get("synopsisUrl") or ""),
                        amount_min=_normalize_amount(it.get("awardFloor")),
                        amount_max=_normalize_amount(it.get("awardCeiling")),
                        deadline=_iso_date(it.get("closeDate")),
                        geographies=["US-National"],
                        org_types=[],
                        focus_areas=[str(it.get("cfdaList", "")).strip()] if it.get("cfdaList") else [],
                        eligibility_notes=str(it.get("applicantTypes") or "").strip() or None,
                    )
                )
            except Exception:
                continue
        return grants

