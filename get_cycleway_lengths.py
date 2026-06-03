import urllib.request
import urllib.parse
import json
import csv
import time
import sys

GEOJSON_URL = "https://raw.githubusercontent.com/itsleeds/uktransportauthorities/main/transport_authorities_2025.geojson"
API_URL = "https://api.ohsome.org/v1/elements/length/groupBy/boundary"
OUTPUT_CSV = "cycleway_lengths.csv"
BATCH_SIZE = 10

def main():
    print(f"Downloading UK transport authorities GeoJSON from: {GEOJSON_URL}...")
    try:
        response = urllib.request.urlopen(GEOJSON_URL)
        geojson = json.loads(response.read().decode('utf-8'))
    except Exception as e:
        print(f"Error downloading GeoJSON: {e}", file=sys.stderr)
        sys.exit(1)

    features = geojson.get('features', [])
    num_features = len(features)
    print(f"Loaded {num_features} regions.")

    # Prepare features: ensure 'id' property matches 'name'
    for feat in features:
        name = feat.get('properties', {}).get('name')
        if not name:
            name = "Unknown"
        feat['properties']['id'] = name

    all_results = []

    # Query ohsome API in batches
    for i in range(0, num_features, BATCH_SIZE):
        batch_features = features[i:i+BATCH_SIZE]
        batch_names = [f.get('properties', {}).get('name') for f in batch_features]
        print(f"Querying batch {i//BATCH_SIZE + 1} ({len(batch_features)} regions): {', '.join(batch_names)}...")

        batch_geojson = {
            "type": "FeatureCollection",
            "features": batch_features
        }

        payload = {
            'bpolys': json.dumps(batch_geojson),
            'filter': 'highway=cycleway',
            'time': '2016-12-30,2017-12-30,2018-12-30,2019-12-30,2020-12-30,2021-12-30,2022-12-30,2023-12-30,2024-12-30,2025-12-30'
        }

        data = urllib.parse.urlencode(payload).encode('utf-8')
        req = urllib.request.Request(
            API_URL,
            data=data,
            headers={'Content-Type': 'application/x-www-form-urlencoded'}
        )

        success = False
        retries = 3
        while not success and retries > 0:
            try:
                with urllib.request.urlopen(req) as resp:
                    res = json.loads(resp.read().decode('utf-8'))
                    groups = res.get('groupByResult', [])
                    for group in groups:
                        region_name = group.get('groupByObject')
                        series = group.get('result', [])
                        for point in series:
                            timestamp = point.get('timestamp')
                            # clean up timestamp to YYYY-MM-DD
                            date_str = timestamp.split('T')[0] if timestamp else ""
                            length_meters = point.get('value', 0.0)
                            all_results.append({
                                'region': region_name,
                                'date': date_str,
                                'length_meters': length_meters
                            })
                    success = True
                    print("  Batch queried successfully.")
            except Exception as e:
                retries -= 1
                print(f"  Error querying batch (retries left: {retries}): {e}", file=sys.stderr)
                if retries > 0:
                    time.sleep(2)
                else:
                    print("  Failed to query batch after retries. Exiting.", file=sys.stderr)
                    sys.exit(1)

        # Pause slightly between batches to be respectful of the server
        time.sleep(1)

    # Write to CSV
    print(f"Writing results to {OUTPUT_CSV}...")
    try:
        with open(OUTPUT_CSV, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['region', 'date', 'length_meters'])
            writer.writeheader()
            writer.writerows(all_results)
        print("Success! Data saved to CSV.")
    except Exception as e:
        print(f"Error writing CSV: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
