from urllib.parse import urlsplit


BOARD_UNAVAILABLE_EXIT_CODE = 75


class CareerBoardUnavailable(RuntimeError):
    """The provider explicitly reports that its careers site is unavailable."""


def check_board_availability(response, provider):
    if provider == "Workday":
        redirects = (hop.headers.get("location", "") for hop in response.history)
        destination = urlsplit(response.url) if isinstance(response.url, str) else urlsplit("")
        if (
            destination.hostname in {"community.workday.com", "static.community.workday.com"}
            and destination.path.startswith("/maintenance-page")
        ) or any("/wday/drs/outage" in location for location in redirects):
            raise CareerBoardUnavailable("Workday redirected to its maintenance page.")

    if "text/html" not in response.headers.get("content-type", ""):
        return
    page = response.text.casefold()
    if provider == "Deloitte" and response.status_code == 406 and "please try again later" in page:
        raise CareerBoardUnavailable("Deloitte declined the request and asked to try again later (HTTP 406).")
    if provider == "Oracle" and "<title>planned outage</title>" in page:
        raise CareerBoardUnavailable("Oracle Cloud Recruiting is under scheduled maintenance.")
    if provider == "Workday" and "workday is currently unavailable" in page:
        raise CareerBoardUnavailable("Workday says its careers site is currently unavailable.")


def career_json(response, provider):
    check_board_availability(response, provider)
    response.raise_for_status()
    return response.json()
