"""Settings of both crews."""

# The two research agents use it with reasoning_effort="none": OpenAI's Chat Completions
# API accepts tools for gpt-6-luna only without reasoning.
MODEL_NAME = "gpt-6-luna"

# More crews at the same time can run into the rate limits of the APIs.
MAX_PARALLEL_CHAPTERS = 4
