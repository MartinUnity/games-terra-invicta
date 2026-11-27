import os

# The repository root is derived from this file's own location
# (scripts/data/config.py -> three levels up), so the checkout can be
# moved or cloned anywhere without editing a hardcoded path.
BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
DATA_DIR = os.path.join(BASE_DIR, "data")


def data_path(filename: str) -> str:
    """Path inside data/ -- generated savegame output and its inputs."""
    return os.path.join(DATA_DIR, filename)


def repo_path(filename: str) -> str:
    """Path relative to the repository root."""
    return os.path.join(BASE_DIR, filename)


# Consumed by scripts/data/extraction.py and scripts/data/show-data.py.
# The CSVs are generated: never hand-edit them, re-run extraction.py.
CAMPAIGN_HISTORY = data_path("campaign_history.csv")
SPACE_INFRA = data_path("space_infrastructure.csv")
DASHBOARD_STATE = data_path("dashboard_state.json")
CONFIG_YML = repo_path("config.yml")
SAVE_DIR = repo_path("terra-invicta-save/Saves")
