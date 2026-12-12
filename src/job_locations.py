import re

from src.region import CALIFORNIA


WASHINGTON_STATE = re.compile(r"(?:^|[,(/–—-])\s*(?:washington|wa)\b", re.IGNORECASE)
WASHINGTON_CITIES = re.compile(
    r"\b(?:seattle|bellevue|redmond|kirkland|tacoma|spokane|everett|"
    r"issaquah|renton|bothell|sammamish|bremerton)\b",
    re.IGNORECASE,
)
WASHINGTON_DC = re.compile(
    r"\bwashington\s*,?\s*d\.?\s*c\.?\b|\bdistrict of columbia\b"
    r"|(?:^|,)\s*d\.?\s*c\.?\s*(?=,|$)",
    re.IGNORECASE,
)
REMOTE = re.compile(r"\bremote\b", re.IGNORECASE)
US_REMOTE_WORDS = re.compile(
    r"\b(?:u\.?s\.?a?\.?|united states(?: of america)?|anywhere|nationwide|"
    r"global|worldwide|north america|americas|amer|west coast|western|pacific(?: time)?|fully|"
    r"only|based|work from home|remote)\b",
    re.IGNORECASE,
)
REMOTE_PREPOSITION = re.compile(r"\b(?:remote|based)\s+(?:in|within)\s+(?:the\s+)?", re.IGNORECASE)


def is_washington(location):
    return bool(
        location
        and "australia" not in location.lower()
        and not re.search(r"\bwest virginia\b", location, re.IGNORECASE)
        and not WASHINGTON_DC.search(location)
        and (WASHINGTON_STATE.search(location) or WASHINGTON_CITIES.search(location))
    )


CALIFORNIA_LOCATION = re.compile(
    r"\b(?:california|san francisco|bay area|los angeles|san diego|sacramento|santa clara|"
    r"sunnyvale|mountain view|palo alto|menlo park|redwood city|san mateo|cupertino|"
    r"irvine|santa monica|san jose|fremont|oakland|burbank|san bruno|pleasanton|"
    r"san ramon|san carlos|berkeley|milpitas|san leandro|san luis obispo)\b"
    r"|(?:^|[,(/–—-])\s*CA\b", re.IGNORECASE,
)
OUTSIDE_CALIFORNIA = re.compile(
    r"\b(?:canada|ontario(?!,\s*CA\b)|quebec|british columbia|toronto|vancouver|montreal|"
    r"costa rica|mexico|australia)\b|^(?:CA\s*[-,]\s*Remote|Remote\s*[-,]\s*CA)$", re.IGNORECASE,
)


def in_state(location):
    if CALIFORNIA:
        return bool(location and CALIFORNIA_LOCATION.search(location) and not OUTSIDE_CALIFORNIA.search(location))
    return is_washington(location)


def is_us_remote(location):
    if not location or not REMOTE.search(location):
        return False
    remainder = US_REMOTE_WORDS.sub("", REMOTE_PREPOSITION.sub(" ", location))
    return not any(character.isalnum() for character in remainder)


def matches_location(*locations):
    for location in locations:
        if not isinstance(location, str):
            continue
        # Lowercase "or" separates alternatives. Uppercase OR is Oregon.
        for place in re.split(r"\s*(?:;|\||\n)\s*|\s+or\s+", location):
            if in_state(place) or is_us_remote(place):
                return True
    return False


REMOTE_EXCLUSIONS = re.compile(
    r"\b(?:not eligible (?:to be hired )?in|cannot (?:be based|hire|employ) in|not currently hiring in|"
    r"not available in|excludes?|excluding|except(?: for)?)\s+([^\n;]+?)(?=\.(?:\s|$)|[;\n]|$)",
    re.IGNORECASE,
)
WASHINGTON_ELIGIBILITY = re.compile(r"\b(?:Washington(?!\s*,?\s*D\.?\s*C\.?)|WA|Seattle)\b", re.IGNORECASE)
STATE_ELIGIBILITY = re.compile(r"\b(?:california|CA|san francisco|los angeles)\b", re.I) if CALIFORNIA else WASHINGTON_ELIGIBILITY
REMOTE_RESIDENCY_REQUIREMENT = re.compile(
    r"\b(?:(?:must|(?:is|are) required to)\s+(?:currently\s+)?(?:live|reside|be (?:based|located))"
    r"\s+(?:in|within|on)|(?:remote (?:work|hiring)|(?:this|the) (?:remote )?(?:role|position))"
    r"\s+(?:(?:is|are)\s+)?(?:only (?:available|open|eligible)|limited)\s+(?:to|in))\s+([^\n;.!?]+)",
    re.IGNORECASE,
)
OTHER_REGION = re.compile(
    r"\b(?:east(?:ern)? coast|north[- ]?east(?:ern)?|midwest(?:ern)?|"
    r"(?:eastern|central|mountain) time(?: ?zones?)?|"
    r"alabama|alaska|arizona|arkansas|california|washington|seattle|colorado|connecticut|delaware|florida|"
    r"georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|"
    r"massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|"
    r"new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|"
    r"oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|"
    r"texas|utah|vermont|virginia|west virginia|wisconsin|wyoming|"
    r"san francisco|boston|austin|dallas|district of columbia|CA|WA)\b",
    re.IGNORECASE,
)
SHARED_REMOTE_REGION = re.compile(
    r"\b(?:pacific time(?: ?zones?)?|west coast|anywhere in the united states)\b", re.IGNORECASE,
)


def eligible_locations(locations, description):
    """Keep office locations and remove remote options with incompatible hiring requirements."""
    locations = tuple(locations)
    if not any(REMOTE.search(place) for place in locations):
        return locations
    text = "\n".join((*locations, description))
    exclusions = REMOTE_EXCLUSIONS.findall(text)
    requirements = REMOTE_RESIDENCY_REQUIREMENT.findall(text)
    state_excluded = any(STATE_ELIGIBILITY.search(place) for place in exclusions)
    incompatible_residence = any(
        OTHER_REGION.search(place)
        and not STATE_ELIGIBILITY.search(place)
        and not SHARED_REMOTE_REGION.search(place)
        for place in requirements
    )
    if state_excluded or incompatible_residence:
        return tuple(place for place in locations if not REMOTE.search(place))
    return locations


def workday_location_ids(response, matches=matches_location, facet_parameter="locations"):
    """Return matching IDs from a Workday location facet, including nested facets."""
    facets = response["facets"]
    pending = list(facets)
    while pending:
        facet = pending.pop()
        if facet.get("facetParameter") == facet_parameter:
            return [
                entry["id"] for entry in facet.get("values", [])
                if matches(entry.get("descriptor"))
            ]
        pending.extend(facet.get("values", []))
    return []
