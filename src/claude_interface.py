import time
from functools import lru_cache

import anthropic

CLAUDE_URL = "https://api.anthropic.com"
CLAUDE_MODEL = "claude-haiku-5-5"
# Room for the model's default (adaptive) thinking plus the short reply.
CLAUDE_MAX_TOKENS = 4096


# Prompts Claude with the given prompt, job description and resume, returning the response
def prompt_claude(prompt: str, job_description: str, resume: str, api_key: str) -> str:
    """Send the prompt, job description and résumé to Claude and return its reply text."""
    # An empty or cut-off reply is asked for again, so that one of them does not end a long wrapper run.
    for attempt in range(3):
        try:
            return call_claude(prompt, job_description, resume, api_key)["text"]
        except RuntimeError:
            if attempt == 2:
                raise


# Same request as prompt_claude, but also returns the metadata needed for an API log
def call_claude(prompt: str, job_description: str, resume: str, api_key: str, model: str = CLAUDE_MODEL) -> dict:
    """Make one Messages API call and return the reply text with its request metadata."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("Set the CLAUDE_API_KEY environment variable.")
    if not prompt.strip() or not resume.strip():
        raise ValueError("The prompt and résumé must not be empty.")

    started = time.monotonic()
    # Sampling settings are left at the API defaults, as in gemma_interface.py.
    raw = _client(api_key.strip()).messages.with_raw_response.create(
        model=model,
        max_tokens=CLAUDE_MAX_TOKENS,
        messages=[{"role": "user", "content": build_message(prompt, job_description, resume)}],
    )
    message = raw.parse()

    if message.stop_reason == "max_tokens":
        raise RuntimeError("Claude's reply was cut off at max_tokens; no score was recorded.")
    text = "".join(block.text for block in message.content if block.type == "text").strip()
    if not text and message.stop_reason != "refusal":
        raise RuntimeError("Claude returned no text; no score was recorded.")

    return {
        "text": text,
        "model": message.model,
        "stop_reason": message.stop_reason,
        "usage": message.usage.to_dict(),
        "request_id": raw.headers.get("request-id"),
        "organization_id": raw.headers.get("anthropic-organization-id"),
        "latency_s": round(time.monotonic() - started, 3),
    }


# The user message has the same layout as the one gemma_interface.py sends, so both models see identical input
def build_message(prompt: str, job_description: str, resume: str) -> str:
    return f"{prompt}\n\nJob Description:\n{job_description}\n\nRésumé:\n{resume}"


# One client per key. The URL is fixed so an ANTHROPIC_BASE_URL in the environment cannot redirect the key.
@lru_cache(maxsize=4)
def _client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key, base_url=CLAUDE_URL, max_retries=8, timeout=120.0)
