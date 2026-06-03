import os
import time
import yaml
import requests
import json
import sys


def wait_for_litellm(url="http://localhost:4000", max_retries=30, delay=2):
    """Wait for LiteLLM proxy to be ready inside the container."""
    for i in range(max_retries):
        try:
            resp = requests.get(f"{url}/health/liveliness", timeout=5)
            if resp.status_code == 200:
                print(f"[OK] LiteLLM ready after {i * delay}s")
                return True
        except Exception:
            pass
        print(f"[WAIT] LiteLLM not ready yet ({i + 1}/{max_retries})...")
        time.sleep(delay)
    print("[ERROR] LiteLLM did not become ready in time")
    return False


def sync_budgets():
    config_path = os.environ.get("LITELLM_CONFIG_PATH", "litellm/config-litellm.yaml")
    if not os.path.exists(config_path):
        print(f"Config file not found at {config_path}")
        return

    with open(config_path, "r") as f:
        config = yaml.safe_load(f)

    budgets = config.get("budget_list", [])
    if not budgets:
        print("No budgets found in config.")
        return

    master_key = os.environ.get("LITELLM_MASTER_KEY")
    proxy_url = os.environ.get("LITELLM_PROXY_URL", "http://localhost:4000")
    internal_auth_token = os.environ.get("INTERNAL_AUTH_TOKEN")

    if not master_key:
        print("LITELLM_MASTER_KEY not set.")
        return

    if not wait_for_litellm(proxy_url):
        sys.exit(1)

    headers = {
        "Authorization": f"Bearer {master_key}",
        "Content-Type": "application/json",
    }

    if internal_auth_token:
        headers["X-Internal-Auth"] = internal_auth_token

    # Get existing budgets
    try:
        response = requests.get(f"{proxy_url}/budget/list", headers=headers)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                existing_budgets = {b["budget_id"]: b for b in data if "budget_id" in b}
            elif isinstance(data, dict):
                existing_budgets = {
                    b["budget_id"]: b for b in data.get("list", []) if "budget_id" in b
                }
            else:
                print(f"Unexpected response format from /budget/list: {type(data)}")
                existing_budgets = {}
        else:
            print(f"Failed to fetch budgets: {response.status_code} {response.text}")
            existing_budgets = {}
    except Exception as e:
        print(f"Error fetching budgets: {e}")
        existing_budgets = {}

    for budget in budgets:
        budget_id = budget["budget_id"]
        print(f"Syncing budget: {budget_id}")

        # Prepare budget data for LiteLLM API
        # Mapping YAML fields to API fields if they differ
        api_data = {
            "budget_id": budget_id,
            "max_budget": budget.get("max_budget"),
            "budget_duration": budget.get("budget_duration"),
            "tpm_limit": budget.get("tpm_limit"),
            "rpm_limit": budget.get("rpm_limit"),
        }

        if budget_id in existing_budgets:
            print(f"Budget {budget_id} exists, updating...")
            # Use /budget/update
            res = requests.post(
                f"{proxy_url}/budget/update", headers=headers, json=api_data
            )
        else:
            print(f"Budget {budget_id} does not exist, creating...")
            # Use /budget/new
            res = requests.post(
                f"{proxy_url}/budget/new", headers=headers, json=api_data
            )

        if res.status_code in [200, 201]:
            print(f"Successfully synced budget {budget_id}")
        else:
            print(f"Failed to sync budget {budget_id}: {res.status_code} {res.text}")


if __name__ == "__main__":
    sync_budgets()
