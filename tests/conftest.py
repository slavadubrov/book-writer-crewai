"""crewAI reads these settings on import: no usage data, no version check, no files in ~."""

import os
import tempfile

HOME = tempfile.TemporaryDirectory()
os.environ |= {
    "HOME": HOME.name,
    "CREWAI_DISABLE_TELEMETRY": "true",
    "CREWAI_DISABLE_VERSION_CHECK": "true",
    "PYTHON_DOTENV_DISABLED": "1",
    "OPENAI_API_KEY": "not-a-key",
    "SERPER_API_KEY": "not-a-key",
}
