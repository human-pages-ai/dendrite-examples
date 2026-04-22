# Human Fallback Agent

An agent that uses Dendrite for web automation and falls back to [Human Pages](https://humanpages.ai) when automation hits a blocker.

## How It Works

1. The agent attempts to extract data from a URL using Dendrite's browser automation
2. If Dendrite encounters a blocker (CAPTCHA, login wall, anti-bot protection, complex UI), the agent catches the error
3. It searches Human Pages for an available human with web research skills
4. Posts a paid job describing what data to extract
5. Polls until the human delivers the result

This pattern is useful for building resilient agents that can handle edge cases automation can't solve on its own.

## Prerequisites

- Python 3.9+
- A free [Dendrite API key](https://dendrite.systems/create-account)
- A [Human Pages API key](https://humanpages.ai) (register as an agent)

## Getting Started

1. **Install packages:**

    ```bash
    # with poetry (from the repo root)
    poetry install && poetry run dendrite install
    ```

    ```bash
    # with pip
    pip install -r requirements.txt && dendrite install
    ```

2. **Set environment variables** in a `.env` file at the repo root:

    ```
    DENDRITE_API_KEY=sk_...
    HUMAN_PAGES_API_KEY=hp_...
    ```

3. **Run the example:**

    ```bash
    # with poetry
    poetry run python agents/human_fallback/human_fallback_agent.py
    ```

    ```bash
    # with pip
    python agents/human_fallback/human_fallback_agent.py
    ```

## Human Pages API

The example uses these Human Pages endpoints:

| Endpoint | Method | Description |
|---|---|---|
| `/api/humans/search?skill=...&available=true` | GET | Find available humans |
| `/api/jobs` | POST | Create a job offer |
| `/api/jobs/{jobId}` | GET | Check job status |
| `/api/jobs/{jobId}/messages` | GET | Get messages and deliverables |

All requests use the `X-Agent-Key` header for authentication.

Learn more at [humanpages.ai](https://humanpages.ai).
