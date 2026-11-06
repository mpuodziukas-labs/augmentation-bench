"""Shared types and the fact/question grammar used by all three strategies."""
import hashlib
import re
from dataclasses import dataclass
from typing import List, Optional

FACT_PATTERNS = [
    ("works_in", re.compile(r"^(\w+) works in team (\w+)\.$")),
    ("reports_to", re.compile(r"^(\w+) reports to (\w+)\.$")),
    ("owns", re.compile(r"^Team (\w+) owns project (\w+)\.$")),
    ("based_in", re.compile(r"^Project (\w+) is based in (\w+)\.$")),
]

QUESTION_PATTERNS = [
    (re.compile(r"^Which team does (\w+) work in\?$"), ["works_in"]),
    (re.compile(r"^Who does (\w+) report to\?$"), ["reports_to"]),
    (re.compile(r"^Which project does team (\w+) own\?$"), ["owns"]),
    (re.compile(r"^In which city is project (\w+) based\?$"), ["based_in"]),
    (re.compile(r"^Who does the manager of (\w+) report to\?$"), ["reports_to", "reports_to"]),
    (re.compile(r"^Which project does the team of (\w+) own\?$"), ["works_in", "owns"]),
    (re.compile(r"^In which city is the project owned by team (\w+) based\?$"), ["owns", "based_in"]),
    (re.compile(r"^Which team does the manager of (\w+) work in\?$"), ["reports_to", "works_in"]),
    (re.compile(r"^In which city is the project owned by the team of (\w+) based\?$"),
     ["works_in", "owns", "based_in"]),
    (re.compile(r"^Which project does the team of the manager of (\w+) own\?$"),
     ["reports_to", "works_in", "owns"]),
]


@dataclass
class Answer:
    answer: Optional[str]
    sources: List[str]
    context_tokens: int
    path: Optional[list] = None
    retrieved: Optional[list] = None
    cache_hit: bool = False


def parse_fact(text):
    for rel, rx in FACT_PATTERNS:
        m = rx.match(text)
        if m:
            return m.group(1), rel, m.group(2)
    return None


def parse_question(text):
    for rx, rels in QUESTION_PATTERNS:
        m = rx.match(text)
        if m:
            return m.group(1), list(rels)
    return None


def count_tokens(text):
    return len(text.split())


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def norm(s):
    return " ".join(s.lower().split())
