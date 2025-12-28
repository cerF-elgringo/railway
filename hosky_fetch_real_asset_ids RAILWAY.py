import requests
import csv
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm  # progress bar
import os

# trigger redeploy

# ===== CONFIG =====
POLICY_ID = "a5bb0e5bb275a573d744a021f9b3bff73595468e002755b447e01559"
BLOCKFROST_API_KEY = "mainnetRd9jSWGXwWWDrJntXTON3rgFygJNGrWt"
CSV_FILENAME = os.path.join("/app", "hosky_blockfrost_full_metadata.csv")  # Railway writes to /app
BATCH_SAVE = 100
MAX_WORKERS = 50
BASE_URL = "https://cardano-mainnet.blockfrost.io/api/v0"

HEADERS = {"project_id": BLOCKFROST_API_KEY}

# ===== FUNCTIONS =====
def fetch_assets(policy_id, page=1):
    url = f"{BASE_URL}/assets/policy/{policy_id}?page={page}&count=100"
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    return response.json()

def fetch_metadata(asset_id):
    url = f"{BASE_URL}/assets/{asset_id}"
    try:
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"[ERROR] Failed to fetch {asset_id}: {e}")
        return None

def extract_cg_number(metadata):
    try:
        name = metadata['onchain_metadata']['name']
        match = re.search(r'NFT (\d+)', name)
        if match:
            return int(match.group(1))
    except (KeyError, TypeError):
        return None

# ===== MAIN SCRIPT =====
def main():
    print("Fetching all asset IDs...")
    all_assets = []
    page = 1
    while True:
        assets_page = fetch_assets(POLICY_ID, page)
        if not assets_page:
            break
        all_assets.extend(assets_page)
        print(f"Fetched {len(all_assets)} assets so far...")
        page += 1

    print(f"\nTotal assets to process: {len(all_assets)}")

    # Prepare CSV with header
    with open(CSV_FILENAME, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["CG #", "Fingerprint"])

    results_batch = []

    # ===== Parallel metadata fetch =====
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_asset = {executor.submit(fetch_metadata, a['asset']): a['asset'] for a in all_assets}

        for future in tqdm(as_completed(future_to_asset), total=len(all_assets), desc="Processing NFTs", ncols=100):
            metadata = future.result()
            if metadata:
                cg_number = extract_cg_number(metadata)
                fingerprint = metadata.get("asset")
                if cg_number and fingerprint:
                    results_batch.append((cg_number, fingerprint))

            # Write to CSV every BATCH_SAVE entries
            if len(results_batch) >= BATCH_SAVE:
                with open(CSV_FILENAME, "a", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerows(results_batch)
                results_batch.clear()

    # Write any remaining entries
    if results_batch:
        with open(CSV_FILENAME, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(results_batch)

    print(f"Done! CSV saved as '{CSV_FILENAME}'. You can download it from Railway's dashboard.")

if __name__ == "__main__":
    main()






