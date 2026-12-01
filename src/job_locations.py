import re


WASHINGTON = re.compile(
    r"\b(?:washington|seattle|bellevue|redmond|kirkland|tacoma|spokane|"
    r"everett|issaquah|renton|bothell|sammamish|bremerton)\b|\bwa\b",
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
    r"global|worldwide|north america|americas|west coast|western|pacific(?: time)?|fully|"
    r"only|within|in|based|work from home|remote)\b",
    re.IGNORECASE,
)


def is_washington(location):
    return bool(
        location
        and "australia" not in location.lower()
        and not re.search(r"\bwest virginia\b", location, re.IGNORECASE)
        and not WASHINGTON_DC.search(location)
        and WASHINGTON.search(location)
    )


def is_us_remote(location):
    if not location or not REMOTE.search(location):
        return False
    remainder = US_REMOTE_WORDS.sub("", location)
    return not any(character.isalnum() for character in remainder)


def matches_location(*locations):
    for location in locations:
        if not isinstance(location, str):
            continue
        for place in re.split(r"\s*(?:;|\||\n|\bor\b|\s/\s)\s*", location, flags=re.IGNORECASE):
            if is_washington(place) or is_us_remote(place):
                return True
    return False


def workday_location_ids(response):
    """Return matching IDs from Workday's nested Locations or Sites facet."""
    facets = response["facets"]
    pending = list(facets)
    while pending:
        facet = pending.pop()
        if facet.get("facetParameter") == "locations":
            return [
                entry["id"] for entry in facet.get("values", [])
                if matches_location(entry.get("descriptor"))
            ]
        pending.extend(facet.get("values", []))
    return []
