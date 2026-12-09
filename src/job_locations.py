import re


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
            if is_washington(place) or is_us_remote(place):
                return True
    return False


REMOTE_EXCLUSIONS = re.compile(
    r"\b(?:not eligible to be hired in|cannot be based in|not currently hiring in|"
    r"not available in|excludes?|excluding|except(?: for)?)\s+([^\n;]+?)(?=\.(?:\s|$)|[;\n]|$)",
    re.IGNORECASE,
)
WASHINGTON_ELIGIBILITY = re.compile(r"\b(?:Washington(?!\s*,?\s*D\.?\s*C\.?)|WA)\b", re.IGNORECASE)


def washington_eligible_locations(locations, description):
    """Apply explicit hiring exclusions to remote locations only."""
    locations = tuple(locations)
    restrictions = REMOTE_EXCLUSIONS.findall("\n".join((*locations, description)))
    if any(WASHINGTON_ELIGIBILITY.search(text) for text in restrictions):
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
