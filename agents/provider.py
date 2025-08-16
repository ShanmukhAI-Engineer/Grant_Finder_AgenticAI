from __future__ import annotations

from typing import Optional
import os

try:
    from langchain_openai import ChatOpenAI  # type: ignore
except Exception:  # pragma: no cover
    ChatOpenAI = None  # type: ignore

try:
    from langchain_groq import ChatGroq  # type: ignore
except Exception:  # pragma: no cover
    ChatGroq = None  # type: ignore


def get_llm(provider: Optional[str] = None, model: Optional[str] = None):
    """Return a LangChain chat model for the chosen provider.

    Auto-detects provider when not specified; returns None if no keys or libs available.
    """
    provider = (provider or os.getenv("LLM_PROVIDER") or "auto").lower()

    # Auto-detect based on available keys
    if provider == "auto":
        if os.getenv("GROQ_API_KEY") and ChatGroq is not None:
            provider = "groq"
        elif os.getenv("OPENAI_API_KEY") and ChatOpenAI is not None:
            provider = "openai"
        else:
            return None

    if provider == "groq" and ChatGroq is not None:
        mdl = model or os.getenv("GROQ_MODEL") or "mixtral-8x7b-32768"
        return ChatGroq(model=mdl, temperature=0.2)

    if provider == "openai" and ChatOpenAI is not None:
        mdl = model or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
        return ChatOpenAI(model=mdl, temperature=0.2)

    return None
