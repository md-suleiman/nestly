"""Optional server-side summary of aggregate, moderated resident feedback."""

import json
import os
from functools import lru_cache
from urllib.error import URLError
from urllib.request import Request, urlopen


@lru_cache(maxsize=256)
def generate(model, aggregate):
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Summarize these aggregate verified resident ratings and deposit reports in two short sentences. Ratings are out of five. Mention the sample size. Use only supplied facts. Do not give guarantees.",
            },
            {"role": "user", "content": aggregate},
        ],
        "max_tokens": 140,
    }
    req = Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    with urlopen(req, timeout=5) as response:
        result = json.load(response)["choices"][0]["message"]["content"]
    if not isinstance(result, str) or not result.strip():
        raise ValueError("Empty summary")
    return result.strip()


def summary(pg):
    if not os.getenv("OPENAI_API_KEY") or not pg["reviews"]:
        return None
    aggregate = dict(
        pg["stats"],
        review_count=len(pg["reviews"]),
        deposit_disputes=sum(r["dispute"] for r in pg["reviews"]),
        delayed_refunds=sum(r["refund"] == "Delayed" for r in pg["reviews"]),
    )
    try:
        return generate(
            os.getenv("OPENAI_MODEL") or "gpt-4o-mini",
            json.dumps(aggregate, sort_keys=True),
        )
    except (
        URLError,
        TimeoutError,
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ):
        return None
