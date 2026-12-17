"""
Fetch live AWS/Azure/GCP prices and dump to a JSON snapshot.
Run this yourself, in your own Terminal, OUTSIDE Claude -- it needs to
reach pricing.us-east-1.amazonaws.com, prices.azure.com and
cloudbilling.googleapis.com directly, with no Claude proxy in the way.

Usage (from the repo's cmo_journal_code/ directory):
    python3 fetch_live_pricing.py
"""
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.services.pricing import ServiceDataCache

cache = ServiceDataCache()
# Use the full pipeline (fetch -> merge -> enforce price sanity check),
# not the raw per-provider fetch, so out-of-range live prices actually
# get corrected rather than passed through untouched.
result = cache.fetch_cloud_pricing_data()

snapshot = {
    "fetched_at": datetime.datetime.now().isoformat(),
    "costs": result.get("costs", {}),
    "pricing_sources": result.get("pricing_sources", {}),
    "price_validation": result.get("price_validation", {}),
    "api_status": result.get("api_status", {}),
}

out_path = "experiments/results/live_pricing_snapshot.json"
with open(out_path, "w") as f:
    json.dump(snapshot, f, indent=2)

print("\n=== SUMMARY ===")
print(json.dumps(result.get("pricing_sources", {}), indent=2))
print("\n=== PRICE VALIDATION ===")
pv = result.get("price_validation", {})
print(f"{pv.get('validated_services')}/{pv.get('total_checked')} validated ({pv.get('validation_rate')}%)")
for alert in pv.get("alerts", []):
    print(f"  {alert}")
print(f"\nSaved: {out_path}")
