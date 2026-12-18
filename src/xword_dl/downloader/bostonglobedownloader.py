import requests

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .puzzmodownloader import PuzzmoDownloader
from ..util import (
    join_bylines,
    XWordDLException,
    IPuzzle,
    is_emoji,
    sanitize_for_puzfile,
)


class BostonGlobeDownloader(PuzzmoDownloader):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        headers = headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "*/*",
            "Content-Type": "application/json",
            "Origin": "https://www.puzzmo.com",
            "Referer": "https://www.puzzmo.com/",
            "auth-provider": "custom",
            "authorization": "Bearer ~",
        }

        self.session.headers.update(headers)

        self.puzzle_set = ""
        self.date_string = ""

    # Not relevant as solver is pulled from endpoint in fetch_data
    def find_solver(self, url):
        if not self.date_string:
            return self.find_latest()
        return url

    def fetch_data(self, solver_url):
        ENDPOINT = "https://api.puzzmo.com/graphql"

        QUERY = """
            mutation embedConfigBootstrapQueryMutation($id: ID!, $options: JSON) {
                createGameplayForEmbedConfig(id: $id, options: $options) {
                    config { id puzzleTitle redirectTo flags hostContext type }
                    gameplay {
                        slug completed pointsAwarded
                        puzzle {
                            id name emoji difficulty seriesNumber puzzle
                            game { displayName assetsBaseURL assetsPath jsPath cssPath }
                            authors { name publishingName }
                        }
                    }
                    userStateID
                    embedSessionToken
                }
            }   
        """

        payload = {
            "query": QUERY,
            "variables": {
                "id": self.puzzle_set,
                "options": {
                    "embedID": self.puzzle_set,
                    "dateKey": self.date_string,
                },
            },
        }

        try:
            resp = self.session.post(
                ENDPOINT,
                params={
                    "op": "embedConfigBootstrapQueryMutation"
                },  # matches ?op=... in the curl URL
                json=payload,
                timeout=30,
            )
            resp.raise_for_status()
        except requests.exceptions.HTTPError as http_err:
            raise XWordDLException(f"HTTP error occurred: {http_err}")
        except requests.exceptions.RequestException as err:
            raise XWordDLException(f"Network or connection error occurred: {err}")

        response = resp.json()
        if response.get("errors"):
            error = response["message"]
            raise XWordDLException(f"Puzzmo error: {error}")

        try:
            node = response["data"]["createGameplayForEmbedConfig"]
            xw_data = node["gameplay"]["puzzle"]
        except KeyError:
            raise XWordDLException("Unable to extract puzzle data.")

        return xw_data

    def parse_xword(self, xw_data):
        xd_data = xw_data["puzzle"]
        puzzle = self.parse_xd_format(xd_data)
        # Override xd metadata with more reliable API results
        puzzle.title = xw_data.get("name", "")
        puzzle.author = join_bylines(
            [a.get("publishingName") or a.get("name") for a in xw_data["authors"]]
        )
        return puzzle


class BostonGlobeSundayDownloader(BostonGlobeDownloader):
    command = "bgs"
    outlet = "Boston Globe Sunday"
    outlet_prefix = "Boston Globe"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.puzzle_set = "bg-crossword"

    def find_latest(self):
        # BG only publishes unique puzzle on Sundays, other days syndicate Universal
        today = datetime.now(ZoneInfo("America/New_York"))
        offset = (
            today.weekday() - 6
        ) % 7  # 0 if today is Sunday, else days since last Sunday
        latest_sunday = today - timedelta(days=offset)
        return self.find_by_date(latest_sunday)

    def find_by_date(self, dt):
        if dt.weekday() < 6:
            raise XWordDLException(
                f"{dt:%B %-d, %Y} is a {dt:%A}, Boston Globe only publishes unique puzzles on Sunday.\n"
                f"To get the Universal syndicated puzzle published in the Boston Globe on this day, try xword-dl uni -d {dt:%Y/%m/%d}"
            )
        self.date_string = dt.date().isoformat()
        self.date = dt.date()
        # In practice, setting the date_string above does everything we need here.
        return ""


# Non-Sunday puzzles have emojis, which need iPuz
class BostonGlobeMiniDownloader(BostonGlobeDownloader):
    command = "bgm"
    outlet = "Boston Globe Mini"
    outlet_prefix = "Boston Globe Mini"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.puzzle_set = "bg-mini-crossword"

    def find_latest(self):
        today = datetime.now(ZoneInfo("America/New_York"))
        return self.find_by_date(today)

    def find_by_date(self, dt):
        self.date_string = dt.date().isoformat()
        self.date = dt.date()
        # In practice, setting the date_string above does everything we need here.
        return ""

    def download(self, url: str):
        """Download, parse, and return a puzzle at a given URL."""
        solver_url = self.find_solver(url)
        xword_data = self.fetch_data(solver_url)
        puzzle = self.parse_xword(xword_data)
        rebus = puzzle.rebus()
        if puzzle.has_rebus() and any(
            is_emoji(sol)
            for sol in (rebus.get_rebus_solution(i) for i in rebus.get_rebus_squares())
            if sol is not None
        ):
            puzzle = IPuzzle(puzzle)  # No need to sanitize, ipuz is utf-8
            for i, row in enumerate(puzzle.ipuz["solution"]):
                for j, sol in enumerate(row):
                    if is_emoji(sol):
                        existing = puzzle.ipuz["puzzle"][i][j]
                        # keep cell number if it's there, add emoji as pre-fill
                        cell_part = existing if isinstance(existing, int) else None
                        if cell_part is not None:
                            puzzle.ipuz["puzzle"][i][j] = {
                                "cell": cell_part,
                                "value": sol,
                            }
                        else:
                            puzzle.ipuz["puzzle"][i][j] = {"value": sol}
            #                            puzzle.ipuz["solution"][i][j] = None
            return puzzle

        puzzle = sanitize_for_puzfile(
            puzzle, preserve_html=self.settings.get("preserve_html", False)
        )
        return puzzle
