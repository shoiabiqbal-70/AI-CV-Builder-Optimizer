"""Exact, repeatable text matching. The fact check and the ATS score are both built on it."""

import re
from functools import lru_cache

# Common short forms. Keep this list small: a wrong pair would count a skill the user does not have.
_ALIASES = [
    {"javascript", "js"},
    {"typescript", "ts"},
    {"kubernetes", "k8s"},
    {"postgresql", "postgres"},
    {"amazon web services", "aws"},
    {"google cloud platform", "google cloud", "gcp"},
    {"machine learning", "ml"},
    {"natural language processing", "nlp"},
    {"rest api", "rest apis", "restful api", "restful apis"},
    {"ci/cd", "continuous integration"},
    {"node.js", "nodejs", "node"},
    {"react", "react.js", "reactjs"},
    {"microsoft excel", "excel"},
    {"power bi", "powerbi"},
    {"search engine optimization", "seo"},
    {"object oriented programming", "oop"},
    {"scikit-learn", "sklearn"},
    {"a/b testing", "a/b tests", "a/b test"},
]

# Skills to look for in a claim even when the job post does not mention them. If one appears in a
# claim but not in its evidence, the claim is rejected without asking a model.
KNOWN_SKILLS = [
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "C++",
    "C#",
    "PHP",
    "Ruby",
    "Rust",
    "Kotlin",
    "Swift",
    "SQL",
    "HTML",
    "CSS",
    "React",
    "Angular",
    "Vue",
    "Next.js",
    "Node.js",
    "Django",
    "Flask",
    "FastAPI",
    "Spring Boot",
    "Laravel",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "SQLite",
    "Oracle",
    "Docker",
    "Kubernetes",
    "Terraform",
    "Ansible",
    "Jenkins",
    "GitHub Actions",
    "CI/CD",
    "Git",
    "Linux",
    "AWS",
    "Azure",
    "Google Cloud",
    "Lambda",
    "S3",
    "Kafka",
    "RabbitMQ",
    "Airflow",
    "Spark",
    "Hadoop",
    "dbt",
    "Snowflake",
    "BigQuery",
    "Pandas",
    "NumPy",
    "Scikit-learn",
    "TensorFlow",
    "PyTorch",
    "Machine Learning",
    "NLP",
    "Statistics",
    "A/B Testing",
    "Tableau",
    "Power BI",
    "Looker",
    "Excel",
    "R",
    "SAP",
    "Salesforce",
    "HubSpot",
    "Jira",
    "Confluence",
    "Figma",
    "Photoshop",
    "SEO",
    "Google Analytics",
    "Scrum",
    "Agile",
    "Kanban",
    "REST APIs",
    "GraphQL",
    "Microservices",
    "Selenium",
    "Pytest",
]

_NUMBER_WORDS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "twenty": "20",
    "thirty": "30",
    "forty": "40",
    "fifty": "50",
    "hundred": "100",
    "thousand": "1000",
    "million": "1000000",
}


def normalize(text: str) -> str:
    """Lower case, plain quotes and single spaces, so harmless differences do not matter."""
    text = text.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"[‐-―]", "-", text)  # every kind of dash
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=1024)
def _pattern(term: str, synonyms: tuple[str, ...] = ()) -> re.Pattern[str]:
    """One pattern for a skill with all its other names. Each is built once, because the same skills are looked up again and again."""
    names = {normalize(term), *(normalize(s) for s in synonyms)}
    for group in _ALIASES:
        if names & group:
            names |= group
    # The look-arounds allow names that end in symbols, such as C++ and C#. "(?!)" matches nothing, for an empty name.
    words = "|".join(re.escape(name) for name in sorted(names) if name) or "(?!)"
    return re.compile(rf"(?<![\w+#])(?:{words})(?![\w+#])")


def has_term(text: str, term: str, synonyms: list[str] | None = None) -> bool:
    """True if a skill appears as a whole word, so "Java" does not match "JavaScript"."""
    return bool(_pattern(term, tuple(synonyms or ())).search(normalize(text)))


_DENIAL = re.compile(r"\b(never|no|not(?! only)|none|without|cannot|\w+n't|lack|lacking)\b")
_LEARNING = re.compile(r"\b(learn\w*|tutorials?|courses?|stud(y|ied|ying)|interested|hope|want|plan to|beginner|basic\w*)\b")


def shows_skill(text: str, skill: str, synonyms: list[str] | None = None, *, used: bool = False) -> bool:
    """True if the text says the person has a skill. "I have never used Kubernetes" names it but does not show it.

    With used=True, only learning about it is not enough either.
    """
    parts = re.split(r"[.!?;](?=\s|$)|\n|\b(?:but|however|although|though)\b", normalize(text))
    return any(has_term(p, skill, synonyms) and not _DENIAL.search(p) and not (used and _LEARNING.search(p)) for p in parts)


def skills_in(text: str, extra: list[str] | None = None) -> list[str]:
    """Every known skill, plus any extra terms, that the text mentions."""
    # "R" is a single letter, so only count it when it is written as a capital.
    words = normalize(text)  # once for all skills
    found = [s for s in [*KNOWN_SKILLS, *(extra or [])] if _pattern(s).search(words) and (s != "R" or re.search(r"\bR\b", text))]
    return list(dict.fromkeys(found))


def numbers_in(text: str) -> set[str]:
    """All numbers in a text. "four", "4" and "4+" become the same; 1,200 becomes 1200."""
    text = normalize(text)
    # The look-behind skips digits inside names such as S3, K8s or v2.5.
    found = {n.replace(",", "") for n in re.findall(r"(?<![\w.,])\d[\d,]*(?:\.\d+)?", text)}
    # "one" is skipped as a claim because it is usually not a count ("one of the").
    found |= {digit for word, digit in _NUMBER_WORDS.items() if word != "one" and re.search(rf"\b{word}\b", text)}
    for amount, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(k|m)\b", text):  # 20k is also 20000
        found.add(f"{float(amount.replace(',', '')) * (1000 if unit == 'k' else 1_000_000):g}")
    return found


def missing_numbers(claim: str, evidence: str) -> set[str]:
    """Numbers in the claim that the evidence does not contain."""
    return numbers_in(claim) - numbers_in(evidence) - ({"1"} if re.search(r"\bone\b", normalize(evidence)) else set())


def contains_words(evidence: str, value: str) -> bool:
    """True if every word of a name or date appears in the evidence, in any order."""
    words = re.findall(r"[\w+#&.]+", normalize(value))
    haystack = set(re.findall(r"[\w+#&.]+", normalize(evidence)))
    haystack |= {w.rstrip(".") for w in haystack}
    return all(w in haystack or w.rstrip(".") in haystack for w in words)


def squeeze(text: str) -> str:
    """Only the letters and digits, so spacing, line breaks and punctuation do not matter."""
    return re.sub(r"[\W_]+", "", normalize(text))


def contains_quote(source: str, quote: str) -> bool:
    """True if the quote appears in the source. Spaces and line breaks are ignored."""
    return bool(squeeze(quote)) and squeeze(quote) in squeeze(source)
