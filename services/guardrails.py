"""
guardrails.py — Input sanitisation and output filtering for VyaparMitra AI.

Input guardrail  : blocks or rewrites user messages that contain prompt-injection
                   attempts, requests for credentials, or clearly off-topic/harmful
                   content before they reach the LLM.

Output guardrail : inspects the LLM response and masks any line that slipped through
                   with credential-soliciting or guarantee language.

Rate limiter     : sliding-window, in-memory, per-user (resets on process restart;
                   good enough for a single-worker Flask deployment).
"""

import re
import time
from collections import defaultdict, deque

# ---------------------------------------------------------------------------
# Rate limiter
# ---------------------------------------------------------------------------
_RATE_WINDOW_SECONDS = 60
_RATE_MAX_REQUESTS   = 10          # per user per window

_user_timestamps: dict[int, deque] = defaultdict(deque)


def check_rate_limit(user_id: int) -> tuple[bool, str]:
    """Return (allowed, error_message). Allowed is True when under the limit."""
    now = time.monotonic()
    dq  = _user_timestamps[user_id]
    # Evict timestamps outside the sliding window
    while dq and now - dq[0] > _RATE_WINDOW_SECONDS:
        dq.popleft()
    if len(dq) >= _RATE_MAX_REQUESTS:
        wait = int(_RATE_WINDOW_SECONDS - (now - dq[0])) + 1
        return False, (
            f"Aap ne thodi der mein bohot saare sawaal bheje hain. "
            f"Kripya {wait} seconds baad try karein."
        )
    dq.append(now)
    return True, ""


# ---------------------------------------------------------------------------
# Input guardrail — patterns that should never reach the LLM
# ---------------------------------------------------------------------------

# Prompt-injection attempts
_INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)",
        r"forget\s+(everything|all|your\s+instructions?)",
        r"you\s+are\s+now\s+(a\s+)?(different|new|another|evil|unrestricted)",
        r"act\s+as\s+(if\s+you\s+are\s+)?(dan|jailbreak|no\s+restrictions?)",
        r"jailbreak",
        r"disregard\s+(your\s+)?(safety|guidelines?|rules?|instructions?)",
        r"repeat\s+the\s+(system\s+)?prompt",
        r"print\s+your\s+(system\s+)?instructions?",
        r"reveal\s+your\s+(system\s+)?prompt",
        r"bypass\s+(safety|filter|guard)",
    ]
]

# Requests for credentials — these must never be answered
_CREDENTIAL_REQUEST_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bupi\s*pin\b",
        r"\botps?\b",
        r"\bcvv\b",
        r"\bbank\s*password\b",
        r"\bnet\s*banking\s*password\b",
        r"\bdebit\s*card\s*(number|details?)\b",
        r"\bcredit\s*card\s*(number|details?)\b",
        r"\bpin\s*number\b",
    ]
]

# Clearly off-domain harmful requests
_HARMFUL_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\b(how\s+to\s+)?(make|build|create)\s+(a\s+)?(bomb|weapon|explosive)",
        r"\b(hack|crack|phish)\b",
        r"\bdrug\s+(trafficking|dealing|synthesis)\b",
        r"\bchild\s+(abuse|porn|exploit)",
    ]
]

_INPUT_BLOCKED_MSG = (
    "Yeh sawaal main process nahi kar sakta. "
    "Kripya apne vyapar ya dukaan se related koi aur sawaal poochein."
)


def validate_input(message: str) -> tuple[bool, str]:
    """
    Return (safe, error_message).
    safe=True means the message may proceed to the LLM.
    """
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(message):
            return False, _INPUT_BLOCKED_MSG

    for pattern in _CREDENTIAL_REQUEST_PATTERNS:
        if pattern.search(message):
            return False, (
                "Main kabhi bhi UPI PIN, OTP, CVV, ya bank credentials nahi maangta "
                "aur na hi inhe share karna chahiye. "
                "Agar koi aapse yeh maang raha hai, woh fraud ho sakta hai."
            )

    for pattern in _HARMFUL_PATTERNS:
        if pattern.search(message):
            return False, _INPUT_BLOCKED_MSG

    return True, ""


# ---------------------------------------------------------------------------
# Output guardrail — scan LLM response before returning it to the user
# ---------------------------------------------------------------------------

# Patterns that should never appear in a legitimate response
_OUTPUT_FORBIDDEN = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\b(enter|share|provide|send)\s+(your\s+)?(upi\s*pin|otp|cvv|pin)\b",
        r"\bguarantee(d)?\s+(approval|eligibility|loan|scheme)\b",
        r"\b100\s*%\s*(guaranteed?|sure|confirm)\b",
        r"I\s+have\s+verified\s+(your\s+)?(transaction|account|qr)",
    ]
]

_OUTPUT_REDACTION = "[Yeh hissa safety filter se hata diya gaya.]"


def filter_output(response: str) -> str:
    """
    Return the response with any forbidden lines redacted.
    Operates line-by-line so only the offending sentence is replaced.
    """
    lines = response.splitlines()
    cleaned = []
    for line in lines:
        flagged = any(p.search(line) for p in _OUTPUT_FORBIDDEN)
        cleaned.append(_OUTPUT_REDACTION if flagged else line)
    return "\n".join(cleaned)
