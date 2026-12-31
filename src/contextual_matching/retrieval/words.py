"""How the app splits a text into the words that keyword matching compares."""

from __future__ import annotations

from functools import lru_cache

# Words that say nothing about a job.
FILLER_WORDS = frozenset(
    "a about all also am an and any are as at be been both but by can could did do does each "
    "either for from had has have he her his how i if in into is it its may more most must my no "
    "nor not of on or other our out over own per shall she should so some such than that the their "
    "them then there these they this those through to under up upon us was we were what when "
    "where which while who will with within would you your".split()
)
# In capitals it is a field of work.
_NO_FILLER = "IT"

# Around a word. Inside it, as in "Node.js" and "CI/CD", they stay, and "C++" and "C#" keep theirs.
# The page repeats this rule in web/src/words.js.
PUNCTUATION = ".,;:!?()[]{}\"'“”‘’-–—/&|•*"


def bare(word: str) -> str:
    """The word without the punctuation around it."""
    return word.strip(PUNCTUATION)


@lru_cache(maxsize=1 << 16)
def _plain(word: str) -> str | None:
    core = bare(word)
    lower = core.lower()
    return None if not core or (lower in FILLER_WORDS and core != _NO_FILLER) else lower


def plain_words(text: str) -> list[str]:
    """The words of a text without capitals, punctuation around them and filler words."""
    return [plain for word in text.split() if (plain := _plain(word))]


def spellings(text: str) -> dict[str, str]:
    """For each of the ``plain_words`` of a text, how it is first written there."""
    found: dict[str, str] = {}
    for word in text.split():
        if plain := _plain(word):
            found.setdefault(plain, bare(word))
    return found
