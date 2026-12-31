"""Every Gemini call goes through this file, so every token is counted."""
import logging
import time
from dataclasses import dataclass, field

from google import genai
from google.genai import types

from . import config
from .limits import SlidingWindow

log = logging.getLogger("llm")
MAX_WAIT_SECONDS = 40
_calls = SlidingWindow(config.LLM_CALLS_PER_MINUTE, 60)
_client = None


class AssistantUnavailable(Exception):
    """Carries a message that is safe to show to the user."""


@dataclass
class Usage:
    """Collects the model calls made while answering one message."""
    calls: list = field(default_factory=list)

    def add(self, stage, model, input_tokens, output_tokens):
        price_in, price_out = config.PRICES[model]
        self.calls.append({
            "stage": stage,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": (input_tokens * price_in + output_tokens * price_out) / 1_000_000,
        })


def _get_client():
    global _client
    if not config.GEMINI_KEY:
        raise AssistantUnavailable("The assistant is not set up yet: the Gemini API key is missing.")
    if _client is None:
        _client = genai.Client(
            api_key=config.GEMINI_KEY,
            http_options=types.HttpOptions(base_url=config.GEMINI_BASE_URL, timeout=60_000),
        )
    return _client


def _call(request, patient=False):
    """Run one request inside the rate limit, retrying short outages."""
    deadline = time.monotonic() + (600 if patient else MAX_WAIT_SECONDS)
    for attempt in range(3):
        while wait := _calls.wait_time():
            if time.monotonic() + wait > deadline:
                raise AssistantUnavailable("Many people are chatting right now. Please try again in a minute.")
            time.sleep(wait)
        try:
            return request()
        except Exception as error:
            code = getattr(error, "code", None)  # None means the connection itself failed
            log.warning("Gemini call failed: %s %s, attempt %d", type(error).__name__, code, attempt + 1)
            if "budget" in str(error).lower():
                raise AssistantUnavailable("The assistant has used its AI budget for this month.") from error
            if code not in (None, 429, 500, 502, 503, 504) or attempt == 2:
                raise AssistantUnavailable("The AI service did not reply. Please try again.") from error
            # 429 means too many requests this minute, so it needs a longer wait.
            time.sleep((12 if code == 429 else 2) * (attempt + 1))


def generate(usage, stage, contents, system=None, tools=None, schema=None, max_tokens=1024):
    client = _get_client()
    settings = types.GenerateContentConfig(
        system_instruction=system,
        tools=tools,
        temperature=0.2,
        max_output_tokens=max_tokens,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        response_mime_type="application/json" if schema else None,
        response_schema=schema,
    )
    response = _call(lambda: client.models.generate_content(
        model=config.CHAT_MODEL, contents=contents, config=settings))
    used = response.usage_metadata
    if used:
        # Thinking tokens are billed as output.
        output = (used.candidates_token_count or 0) + (used.thoughts_token_count or 0)
        usage.add(stage, config.CHAT_MODEL, used.prompt_token_count or 0, output)
    return response


def embed(usage, stage, text, patient=False):
    client = _get_client()
    response = _call(lambda: client.models.embed_content(
        model=config.EMBED_MODEL,
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=config.EMBED_SIZE),
    ), patient)
    used = getattr(response, "usage_metadata", None)
    tokens = getattr(used, "prompt_token_count", None) or max(1, len(text) // 4)
    usage.add(stage, config.EMBED_MODEL, tokens, 0)
    return response.embeddings[0].values
