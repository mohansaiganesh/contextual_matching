"""Generate job descriptions from resumes with Groq."""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Sequence

from ..config import GROQ_MODEL

PROMPT = """generate a 200 word job description for {subject} without proper nouns
The job description should only include the following, and should not include statements like \
'Here is a 200-word job description for the provided resume:':
A Role summary summarizing the role's responsibilities and objectives
Responsibilities, which should include specific tasks and duties related to the role
Required qualifications, which should include education, certifications, and experience
Desired qualifications, which should include additional education, certifications, and \
experiences that would be beneficial for the role
Additional requirements, which should include any special requirements or constraints related \
to the role
"""

SEPARATOR = "\n---------------------------------\n"


def build_prompt(resumes: Sequence[str]) -> str:
    subject = "this resume" if len(resumes) == 1 else "the following resumes"
    return f'{PROMPT.format(subject=subject)} "{SEPARATOR.join(resumes)}"'


def create_groq_client():
    """Create a client from the GROQ_API_KEY environment variable."""
    if not os.environ.get("GROQ_API_KEY"):
        raise RuntimeError("Set the GROQ_API_KEY environment variable first (see .env.example).")
    try:
        from groq import Groq
    except ImportError as error:
        raise RuntimeError('Install the generator: pip install -e ".[generate]"') from error
    # Retries are handled below so that rate limits can wait longer than the SDK default.
    return Groq(max_retries=0)


class JobDescriptionGenerator:
    def __init__(
        self,
        client,
        model: str = GROQ_MODEL,
        max_retries: int = 6,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.client = client
        self.model = model
        self.max_retries = max_retries
        self.sleep = sleep

    def generate(self, resumes: Sequence[str]) -> str:
        messages = [{"role": "user", "content": build_prompt(resumes)}]
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=1,
                    top_p=1,
                    # Reasoning models spend part of this budget before they write the answer.
                    max_completion_tokens=4096,
                )
            except Exception as error:
                if attempt == self.max_retries or not _is_retryable(error):
                    raise
                self.sleep(_retry_delay(error, attempt))
                continue
            text = (response.choices[0].message.content or "").strip()
            if text:
                return text
        raise RuntimeError(f"{self.model} returned an empty job description")


def _is_retryable(error: Exception) -> bool:
    status = getattr(error, "status_code", None)
    if status is not None:
        return status in (408, 409, 429) or status >= 500
    # Connection errors and timeouts carry no status code.
    return type(error).__name__ in {"APIConnectionError", "APITimeoutError"}


def _retry_delay(error: Exception, attempt: int) -> float:
    headers = getattr(getattr(error, "response", None), "headers", None) or {}
    try:
        return float(headers["retry-after"])
    except (KeyError, TypeError, ValueError):
        return min(2.0**attempt, 60.0)
