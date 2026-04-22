# Human fallback agent using Dendrite SDK and Human Pages API:
# 1. Attempts to complete a web task using Dendrite browser automation
# 2. When automation hits a blocker (CAPTCHA, login wall, complex UI),
#    falls back to posting the task on Human Pages for a real human to complete
# 3. Polls the job until a human delivers the result
#
# Uses Dendrite for browser automation and Human Pages (humanpages.ai)
# as a fallback when automation alone isn't enough.

import asyncio
import os
import time
from typing import Optional

import requests
from dendrite import AsyncDendrite, DendriteException
from dotenv import load_dotenv

load_dotenv()

HUMAN_PAGES_BASE_URL = "https://humanpages.ai"
HUMAN_PAGES_API_KEY = os.getenv("HUMAN_PAGES_API_KEY", "")

HP_HEADERS = {
    "Content-Type": "application/json",
    "X-Agent-Key": HUMAN_PAGES_API_KEY,
}


def search_humans(skill: str) -> list:
    """Search Human Pages for available humans with a given skill."""
    resp = requests.get(
        f"{HUMAN_PAGES_BASE_URL}/api/humans/search",
        params={"skill": skill, "available": "true"},
        headers=HP_HEADERS,
    )
    resp.raise_for_status()
    return resp.json().get("humans", [])


def create_job(human_id: str, title: str, description: str, price_usdc: float = 5.0, deadline_hours: int = 24) -> dict:
    """Create a job offer on Human Pages."""
    resp = requests.post(
        f"{HUMAN_PAGES_BASE_URL}/api/jobs",
        json={
            "humanId": human_id,
            "title": title,
            "description": description,
            "priceUsdc": price_usdc,
            "deadlineHours": deadline_hours,
        },
        headers=HP_HEADERS,
    )
    resp.raise_for_status()
    return resp.json()


def get_job_status(job_id: str) -> dict:
    """Check the status of a Human Pages job."""
    resp = requests.get(
        f"{HUMAN_PAGES_BASE_URL}/api/jobs/{job_id}",
        headers=HP_HEADERS,
    )
    resp.raise_for_status()
    return resp.json()


def get_job_messages(job_id: str) -> list:
    """Get messages from a Human Pages job (including the human's deliverables)."""
    resp = requests.get(
        f"{HUMAN_PAGES_BASE_URL}/api/jobs/{job_id}/messages",
        headers=HP_HEADERS,
    )
    resp.raise_for_status()
    return resp.json().get("messages", [])


def wait_for_job_completion(job_id: str, poll_interval: int = 30, timeout: int = 3600) -> Optional[dict]:
    """Poll a Human Pages job until it's completed or the timeout is reached."""
    start = time.time()
    while time.time() - start < timeout:
        status = get_job_status(job_id)
        print(f"  Job {job_id} status: {status.get('status', 'unknown')}")

        if status.get("status") in ("completed", "delivered"):
            return status
        if status.get("status") in ("cancelled", "expired", "disputed"):
            print(f"  Job ended with status: {status['status']}")
            return status

        time.sleep(poll_interval)

    print(f"  Timed out waiting for job {job_id}")
    return None


async def scrape_with_fallback(url: str, extraction_prompt: str) -> str:
    """
    Try to extract data from a URL using Dendrite.
    If automation fails, post a job on Human Pages and wait for the result.
    """
    # Step 1: Attempt automated extraction with Dendrite
    print(f"Attempting automated extraction from {url}...")
    try:
        async with AsyncDendrite() as browser:
            await browser.goto(url)

            # Try to dismiss common blockers
            for dismiss_prompt in ["Reject all cookies", "Close popup", "Dismiss banner"]:
                try:
                    btn = await browser.get_element(dismiss_prompt)
                    if btn:
                        await btn.click()
                except DendriteException:
                    pass

            result = await browser.extract(extraction_prompt)
            if result:
                print("Automation succeeded!")
                return str(result)

    except DendriteException as e:
        print(f"Dendrite hit a blocker: {e}")
    except Exception as e:
        print(f"Unexpected automation error: {e}")

    # Step 2: Fall back to Human Pages
    print("Automation failed. Falling back to Human Pages...")

    if not HUMAN_PAGES_API_KEY:
        raise RuntimeError(
            "HUMAN_PAGES_API_KEY is not set. "
            "Get one at https://humanpages.ai to use the human fallback."
        )

    # Find an available human with web research skills
    humans = search_humans("web task")
    if not humans:
        raise RuntimeError("No humans available on Human Pages right now. Try again later.")

    human = humans[0]
    print(f"  Found human: {human.get('name', 'Anonymous')} (id: {human['id']})")

    # Create the job
    job = create_job(
        human_id=human["id"],
        title=f"Extract data from {url}",
        description=(
            f"Please visit this URL and extract the following information:\n\n"
            f"URL: {url}\n\n"
            f"What to extract: {extraction_prompt}\n\n"
            f"Return the extracted data as structured text."
        ),
        price_usdc=5.0,
        deadline_hours=2,
    )
    job_id = job["id"]
    print(f"  Created job {job_id}, waiting for a human to complete it...")

    # Wait for completion
    final_status = wait_for_job_completion(job_id, poll_interval=30, timeout=3600)

    if final_status and final_status.get("status") in ("completed", "delivered"):
        messages = get_job_messages(job_id)
        # Return the last message from the human as the result
        human_messages = [m for m in messages if m.get("senderRole") == "human"]
        if human_messages:
            return human_messages[-1].get("content", "")

    raise RuntimeError(f"Human fallback did not produce a result. Job status: {final_status}")


# Example usage
async def main():
    # Try to scrape a page that might have anti-bot protections
    url = "https://www.example.com/products"
    prompt = "Get a list of products with their names, prices, and availability"

    try:
        result = await scrape_with_fallback(url, prompt)
        print(f"\nResult:\n{result}")
    except RuntimeError as e:
        print(f"\nFailed: {e}")


if __name__ == "__main__":
    asyncio.run(main())
