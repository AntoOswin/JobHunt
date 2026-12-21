from dataclasses import dataclass
import re

from src.job_locations import is_us_remote, in_state


@dataclass(frozen=True)
class Job:
    id: str
    title: str
    url: str
    locations: tuple[str, ...] = ()
    # Set only when a provider facet or posting explicitly verifies the scope.
    scope: str = ""
    previous_ids: tuple[str, ...] = ()


ROLE = re.compile(
    r"\b(?:software|engineer(?:ing)?|developer|sre|devops|devsecops|mlops|"
    r"site reliability|cloud infrastructure|distributed systems|platform operations|"
    r"member of (?:the )?technical staff|capacity planning|finops|threat intelligence|advanced analytics|"
    r"(?:security|infrastructure|systems?|network|telemetry) (?:analyst|architect|specialist)|"
    r"(?:cloud|platform|technical|solutions?|oic) architect|"
    r"data scientist|applied scientist|research scientist)\b",
    re.IGNORECASE,
)
UNRELATED = re.compile(
    r"\b(?:sales engineer|sales engineering|"
    r"customer success engineer|software sales|technical marketing|strategic finance|"
    r"developer (?:advocate|evangelist|relations)|recruiter|intern(?:ship)?|"
    r"new grads?|graduate (?:program|rotation)|electrical engineer|mechanical engineer|"
    r"facilities engineer|civil engineer|structural engineer|structural packaging engineer|"
    r"manufacturing engineer|electrical delivery engineer|mechanical controls engineer|"
    r"enterprise saas sales|deal desk manager|sales development representative)\b",
    re.IGNORECASE,
)
US_REMOTE_SCOPE = re.compile(
    r"\b(?:u\.?s\.?a?|united states|north america|americas|amer|global|worldwide|nationwide|west coast)\b",
    re.IGNORECASE,
)


def is_relevant_role(title):
    return bool(ROLE.search(title) and not UNRELATED.search(title))


def matches_locations(*locations):
    for value in locations:
        for location in re.split(r"\s*[;/|\n]\s*|\s+or\s+", value or ""):
            if in_state(location):
                return True
            if US_REMOTE_SCOPE.search(location) and is_us_remote(location):
                return True
    return False
