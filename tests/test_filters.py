import pytest

from contextual_matching.retrieval.filters import SAME, Filters, Keyword, Matches, find, normal


def has(keyword, text):
    return Keyword.parse(keyword).is_in(normal(text))


@pytest.mark.parametrize(
    ("keyword", "text"),
    [
        ("python", "Skills: PYTHON, Django."),
        ("Python", "Python/Django and Python-based tools"),
        ("Django", "Python,Django,Flask"),
        ("JavaScript", "five years of JS"),
        ("js", "JavaScript"),
        ("K8s", "Kubernetes."),
        ("Amazon Web Services", "AWS-certified"),
        ("test", "wrote tests"),
        ("API", "REST APIs"),
        ("technologies", "a new technology"),
        ("class", "online classes"),
        ("front end", "Front-End developer"),
        ("front-end", "frontend developer"),
        ("project manager", "Senior Project\nManagers"),
        ("head of sales", "Head of Sales, Europe"),
        ("CI/CD", "set up CI/CD and continuous integration"),
        ("bachelor degree", "Bachelor’s degree"),
        ("C", "C/C++"),
        ("C++", "C/C++"),
        ("C#", "(C#)"),
        (".NET", "(.NET), SQL"),
        (".net", "ASP.NET"),
        ("golang", "Services in Go."),
        ("go", "Python, Go, Rust"),
        ("go-to-market", "Go-to-market plans"),
        ("Go to market", "our go-to-market plan"),
        ("it support", "IT support"),
        ("IT", "Head of IT"),
        ("Java or Kotlin", "Kotlin"),
        ("Java OR js", "JavaScript"),
        ("Java | Kotlin", "Java"),
    ],
)
def test_a_keyword_is_found(keyword, text):
    assert has(keyword, text)


@pytest.mark.parametrize(
    ("keyword", "text"),
    [
        ("Java", "JavaScript"),
        ("React", "reacted quickly"),
        ("project manager", "manager of a project"),
        (".NET", "net income"),
        ("go", "ready to go further"),
        ("IT", "it works"),
        ("it support", "customer support"),
        ("SaaS", "SAA-C03"),
        ("Rails", "rail projects"),
        ("Windows", "window cleaner"),
        ("C", "C++ and C#"),
        ("testing", "tests"),
        ("Java or Kotlin", "JavaScript"),
    ],
)
def test_a_keyword_is_not_found(keyword, text):
    assert not has(keyword, text)


@pytest.mark.parametrize("text", ["and the", "", " - ", "Java or the"])
def test_a_keyword_needs_a_useful_word(text):
    with pytest.raises(ValueError, match="no word to look for"):
        Filters.parse(must=[text])


def test_other_names_are_told():
    filters = Filters.parse(
        must=["js", "Python"], nice=["K8s or AWS"], exclude=["React or ReactJS"]
    )
    assert filters.also == {
        "js": ["JavaScript"],
        "K8s or AWS": ["Kubernetes", "Amazon Web Services"],
        "React or ReactJS": ["React.js"],
    }
    assert not Filters.parse()
    assert Filters.parse(must=["a b", "a  b"]).must == Filters.parse(must=["a b"]).must


def test_no_name_is_in_two_groups():
    forms = [form for group in SAME for form in {normal(name) for name in group}]
    assert len(forms) == len(set(forms))


def test_matches_and_checks():
    texts = [normal(t) for t in ("Python, Docker, AWS", "Python intern", "Java", "Python")]
    filters = Filters.parse(["Python"], ["Docker", "AWS"], ["intern"])
    matches = Matches(filters, len(texts), lambda keyword: find(keyword, texts))
    assert matches.shown.tolist() == [True, False, False, True]
    checks = [matches.check(at) for at in range(4)]
    assert [check.matches for check in checks] == matches.shown.tolist()
    assert (checks[0].missing, checks[0].lacking, checks[0].excluded) == ([], [], [])
    assert checks[1].excluded == ["intern"]
    assert (checks[2].missing, checks[2].lacking) == (["Python"], ["Docker", "AWS"])
