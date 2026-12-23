"""The game night announcement."""
from datetime import date

from .sheet import DATE_FORMAT

NO_GAMENIGHT = "Aucune pour l'instant"


def gamenight_message(next_gamenight: str, today: date) -> str:
    if next_gamenight == NO_GAMENIGHT:
        return "Pas de soirée gaming à l'horizon 😢"
    if next_gamenight == today.strftime(DATE_FORMAT):
        return "@everyone OMG SOIRÉE GAMING TOUS LES 5 CE SOIR WOOOOOOH"
    return f"Prochaine soirée gaming le {next_gamenight}"
