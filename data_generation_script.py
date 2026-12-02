import logging
import os
import sys
import time
import requests

# ============================================================
# LOGGING CONFIGURATION
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("JumpCloudAddUsers")

# ============================================================
# CONFIGURATION & PARAMETERS
# ============================================================
BASE_URL = os.getenv("JUMPCLOUD_BASE_URL", "https://console.in.jumpcloud.com").rstrip("/")
API_KEY = os.getenv("JUMPCLOUD_API_KEY")

if not API_KEY:
    logger.error("JUMPCLOUD_API_KEY environment variable is missing!")
    sys.exit(1)

HEADERS = {
    "x-api-key": API_KEY,
    "Accept": "application/json",
    "Content-Type": "application/json",
}

USER_COUNT = int(os.getenv("JC_USER_COUNT", "50"))
REQUEST_DELAY_SECONDS = float(os.getenv("JC_REQUEST_DELAY_SECONDS", "0.2"))


# ============================================================
# HELPER: RETRY MECHANISM
# ============================================================
def request_with_retry(method: str, url: str, **kwargs) -> requests.Response:
    """Send an API request with retry handling for HTTP 429 rate limits."""
    max_retries = 4
    response = None

    for attempt in range(max_retries):
        try:
            response = requests.request(
                method,
                url,
                headers=HEADERS,
                timeout=30,
                **kwargs,
            )

            if response.status_code != 429:
                return response

            retry_after = int(response.headers.get("Retry-After", "5"))
            logger.warning(
                f"Rate limited (429). Attempt {attempt + 1}/{max_retries}. Retrying in {retry_after}s..."
            )
            time.sleep(retry_after)

        except requests.RequestException as err:
            logger.error(f"Network exception on request to {url}: {err}")
            if attempt == max_retries - 1:
                raise
            time.sleep(2)

    return response


# ============================================================
# CREATE USERS ONLY
# ============================================================
def create_users() -> list[dict]:
    logger.info(f"Creating {USER_COUNT} users against {BASE_URL}...")
    created_users = []
    run_id = int(time.time())

    for i in range(1, USER_COUNT + 1):
        username = f"api.auto.{run_id}.user{i:03d}"
        payload = {
            "username": username,
            "email": f"{username}@example.com",
            "firstname": "API",
            "lastname": f"User{i:03d}",
        }

        response = request_with_retry(
            "POST",
            f"{BASE_URL}/api/systemusers",
            json=payload,
        )

        if response is not None and response.status_code in (200, 201):
            user = response.json()
            user_id = user.get("_id") or user.get("id") or user.get("objectId")
            created_users.append({"id": user_id, "username": username})
            logger.info(f"[{i:02d}/{USER_COUNT}] Created: {username} | ID: {user_id}")
        else:
            status = response.status_code if response is not None else "No response"
            body = response.text if response is not None else ""
            logger.error(f"[{i:02d}/{USER_COUNT}] Failed: {username} | Status: {status} | {body}")

        time.sleep(REQUEST_DELAY_SECONDS)

    logger.info(f"Completed: created {len(created_users)} / {USER_COUNT} users.")
    return created_users


# ============================================================
# ENTRYPOINT
# ============================================================
def main() -> None:
    users = create_users()
    if not users:
        logger.error("No users were created.")
        sys.exit(1)


if __name__ == "__main__":
    main()
