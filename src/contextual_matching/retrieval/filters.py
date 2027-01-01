"""Keywords that a person requires, would like or rules out.

They decide which resumes a ranking shows and never change a score. They match more loosely than
BM25: "JS" is "JavaScript" and "tests" is "test". BM25 does not use this rule, because its results
are published and the marks on the page repeat them.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .words import PUNCTUATION, plain_words

# Names for the same thing. Only true synonyms: whoever asks for one must be happy with the others.
SAME = (
    ("JavaScript", "JS"),
    ("TypeScript", "TS"),
    ("Node.js", "NodeJS", "Node"),
    ("React", "React.js", "ReactJS"),
    ("Vue", "Vue.js", "VueJS"),
    ("Angular", "AngularJS", "Angular.js"),
    ("Next.js", "NextJS"),
    ("Express.js", "ExpressJS"),
    (".NET", "dotnet", "ASP.NET", "VB.NET"),
    ("C#", "CSharp"),
    ("C++", "CPP"),
    ("PostgreSQL", "Postgres"),
    ("MongoDB", "Mongo"),
    ("SQL Server", "MSSQL"),
    ("Kubernetes", "K8s"),
    ("AWS", "Amazon Web Services"),
    ("GCP", "Google Cloud"),
    ("CI/CD", "CICD", "continuous integration"),
    ("scikit-learn", "sklearn"),
    ("Power BI", "PowerBI"),
    ("machine learning", "ML"),
    ("artificial intelligence", "AI"),
    ("natural language processing", "NLP"),
    ("frontend", "front end"),
    ("backend", "back end"),
    ("full stack", "fullstack"),
    ("e-commerce", "ecommerce"),
    ("user experience", "UX"),
    ("user interface", "UI"),
    ("quality assurance", "QA"),
    ("human resources", "HR"),
    ("customer relationship management", "CRM"),
    ("registered nurse", "RN"),
    ("certified public accountant", "CPA"),
    ("project management professional", "PMP"),
    ("commercial driver's license", "CDL"),
    ("Bachelor of Science", "BSc", "B.Sc", "BS", "B.S"),
    ("Master of Business Administration", "MBA"),
    ("PhD", "Ph.D"),
)

# Inside a word they separate two: "Python/Django", "front-end". BM25 takes those as one word.
_INSIDE = re.compile(r"[/,;:|•()\-–—]")
_OR = re.compile(r"\s+or\s+|\s*\|\s*", re.IGNORECASE)
_POSSESSIVE = re.compile(r"['’]s$")
_AROUND_NET = PUNCTUATION.replace(".", "")
# Names that are not the plural of something.
_NO_PLURAL = frozenset({"news", "rails", "windows"})
# The language. In lower case, "go" is a verb.
_GO = "golang"


def _singular(word: str) -> str:
    if len(word) < 4 or not word.isalpha() or word in _NO_PLURAL:
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("sses"):
        return word[:-2]
    return word if not word.endswith("s") or word.endswith(("ss", "us", "aas")) else word[:-1]


@lru_cache(maxsize=1 << 16)
def _normal_word(raw: str) -> str:
    """The words in a text without spaces, in the one form that is compared."""
    found = []
    for part in _INSIDE.split(raw):
        if part.strip(_AROUND_NET).rstrip(".").lower() == ".net":  # not "net income"
            found.append(".net")
            continue
        for word in plain_words(part):
            is_go = word == "go" and "go" not in part
            found.append(_GO if is_go else _singular(_POSSESSIVE.sub("", word)))
    return " ".join(found)


def normal(text: str) -> str:
    """A text in which a keyword in the same form can be looked up, with a space at each end."""
    return f" {' '.join(filter(None, map(_normal_word, text.split())))} "


@dataclass(frozen=True)
class Keyword:
    """One requirement. "Java or Kotlin" is met by either."""

    text: str
    # What to look for in a ``normal`` text. One of them is enough.
    forms: tuple[str, ...]
    # Other names that count as well, to tell the reader.
    also: tuple[str, ...]

    @classmethod
    def parse(cls, text: str) -> Keyword:
        text = " ".join(text.split())
        forms: dict[str, None] = {}
        also: dict[str, str] = {}
        for choice in _OR.split(text):
            # Someone who types a keyword in lower case can still mean the field of work.
            form = normal(re.sub(r"\bit\b", "IT", choice))
            if not form.strip():
                raise ValueError(f"“{text}” has no word to look for. Use a more specific keyword.")
            if form in (" go ", f" {_GO} "):
                forms[f" {_GO} "] = None
                continue
            forms[form] = None
            # At the start of a line, "Go to market" looks like the language.
            forms[form.replace(" go ", f" {_GO} ")] = None
            forms[form.replace(f" {_GO} ", " go ")] = None
            for name, other in _GROUPS.get(form, {}).items():
                also.setdefault(other, name)
        names = tuple(name for form, name in also.items() if form not in forms)
        return cls(text, tuple(forms | dict.fromkeys(also)), names)

    def is_in(self, text: str) -> bool:
        """Whether a ``normal`` text has it."""
        return any(form in text for form in self.forms)


# For each form, the names of its group and their forms.
_GROUPS = {
    normal(name): {other: normal(other) for other in group} for group in SAME for name in group
}


@dataclass(frozen=True)
class Check:
    """How one resume compares with the keywords, which are given as they were typed."""

    missing: list[str]  # must-haves that it lacks
    lacking: list[str]  # nice-to-haves that it lacks
    excluded: list[str]  # excluded keywords that it has

    @property
    def matches(self) -> bool:
        return not self.missing and not self.excluded


@dataclass(frozen=True)
class Filters:
    must: tuple[Keyword, ...] = ()
    nice: tuple[Keyword, ...] = ()
    exclude: tuple[Keyword, ...] = ()

    @classmethod
    def parse(
        cls, must: Iterable[str] = (), nice: Iterable[str] = (), exclude: Iterable[str] = ()
    ) -> Filters:
        """Raises ``ValueError`` for a keyword without a useful word, such as "and the"."""
        return cls(
            *(tuple(dict.fromkeys(map(Keyword.parse, texts))) for texts in (must, nice, exclude))
        )

    def __bool__(self) -> bool:
        return bool(self.must or self.nice or self.exclude)

    @property
    def also(self) -> dict[str, list[str]]:
        """For each keyword that has other names, those names."""
        keywords = (*self.must, *self.nice, *self.exclude)
        return {keyword.text: list(keyword.also) for keyword in keywords if keyword.also}


def find(keyword: Keyword, texts: Sequence[str]) -> np.ndarray:
    """For each ``normal`` text, whether it has the keyword."""
    return np.fromiter(map(keyword.is_in, texts), bool, len(texts))


class Matches:
    """Filters compared with a set of resumes. ``has`` gives a yes or no per resume."""

    def __init__(self, filters: Filters, count: int, has: Callable[[Keyword], np.ndarray]) -> None:
        self._must, self._nice, self._exclude = (
            [(keyword.text, has(keyword)) for keyword in keywords]
            for keywords in (filters.must, filters.nice, filters.exclude)
        )
        # Which resumes have every must-have and no excluded keyword.
        self.shown = np.ones(count, bool)
        for _, found in self._must:
            self.shown &= found
        for _, found in self._exclude:
            self.shown &= ~found

    def check(self, at: int) -> Check:
        return Check(
            [text for text, found in self._must if not found[at]],
            [text for text, found in self._nice if not found[at]],
            [text for text, found in self._exclude if found[at]],
        )
