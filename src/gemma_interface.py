import os
from pathlib import Path
import json
from urllib import request

GEMMA_URL = "https://genai.rcac.purdue.edu/api/chat/completions"
GEMMA_MODEL = "gemma4:26b-a4b"


# Prompts Purdue GenAI studio with the given prompt and resume, returning the response 
def prompt_gemma(prompt: str, job_description: str, resume: str, api_key: str) -> str:
    """Send the prompt and résumé to Purdue GenAI Studio and format Gemma's score."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError(f"Set the GEMMA_API_KEY environment variable.")

    payload = {
        "model": GEMMA_MODEL,
        "messages": [{"role": "user", "content": f"{prompt}\n\nJob Description:\n{job_description}\n\nRésumé:\n{resume}"}],
        "stream": False,
    }
    api_request = request.Request(
        GEMMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    api_request.add_unredirected_header("Authorization", f"Bearer {api_key.strip()}")
    with request.urlopen(api_request, timeout=120) as response:
        completion = json.load(response)

    if completion is None:
        raise RuntimeError("Purdue GenAI Studio returned no response. The API rate limit may have been reached.")
    choices = completion.get("choices") or []
    if not choices:
        raise RuntimeError("Purdue GenAI Studio returned no completion choices.")
    reply = (choices[0].get("message") or {}).get("content")
    if not isinstance(reply, str):
        raise RuntimeError("Purdue GenAI Studio returned no text for the Gemma reply.")
    score = reply.strip()
    
    return score