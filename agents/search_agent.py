from __future__ import annotations

from typing import Any, Dict, List, Optional
from pathlib import Path

from utils.grant_finder import Answers, ExternalOptions, search_external
from utils.grant_finder import Grant, load_local_grants, combine_and_rank
from agents.provider import get_llm


def agent_search_and_rank(
    answers: Answers,
    *,
    use_external: bool = True,
    local_dataset_path: Optional[str] = None,
    external_opts: Optional[ExternalOptions] = None,
    use_agents: bool = False,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    top_n: int = 10,
) -> List[Dict[str, Any]]:
    """End-to-end pipeline used by the UI.

    - Optionally pulls external opportunities (Grants.gov)
    - Optionally loads local dataset
    - Ranks all and (optionally) adds short LLM rationales
    """
    local_grants: List[Grant] = []
    external_grants: List[Grant] = []

    if local_dataset_path:
        try:
            local_grants = load_local_grants(Path(local_dataset_path))
        except Exception:
            local_grants = []

    if use_external:
        opts = external_opts or ExternalOptions(use_external=True)
        external_grants = search_external(answers, opts)

    results = combine_and_rank(local_grants, external_grants, answers, top_n=top_n)

    if use_agents:
        llm = get_llm(provider=provider, model=model)
        if llm is not None:
            # Add a very brief rationale for top results
            for r in results:
                title = r.get("title", "")
                ask = f"In one short sentence, explain why this opportunity could fit: '{title}'. Keep under 20 words."
                try:
                    out = llm.invoke(ask)
                    r["rationale"] = getattr(out, "content", str(out))[:200]
                except Exception:
                    r["rationale"] = None
        else:
            for r in results:
                r["rationale"] = None
    return results
