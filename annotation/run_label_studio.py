"""Start Label Studio on this computer only, with its usage and error reporting turned off.

This is Python and not plain .bat lines because Windows' `set NAME=` deletes a variable
instead of blanking it, and Label Studio then falls back to its own reporting address.
"""
import os
import sys
from pathlib import Path

data = Path(__file__).resolve().parent / "ls_data"
data.mkdir(exist_ok=True)
os.environ.update(LABEL_STUDIO_BASE_DATA_DIR=str(data), COLLECT_ANALYTICS="False", LATEST_VERSION_CHECK="False",
                  SENTRY_DSN="", FRONTEND_SENTRY_DSN="")
sys.argv = ["label-studio", "start", "--internal-host", "127.0.0.1", "--port", "8080", *sys.argv[1:]]

from label_studio.server import main  # noqa: E402

main()
