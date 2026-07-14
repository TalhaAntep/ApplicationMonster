import urllib.request
import json
import time

def run_test():
    print("=== STARTING END-TO-END VERIFICATION TEST ===")
    
    # 1. Check health
    try:
        health_resp = urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5)
        health_data = json.loads(health_resp.read().decode("utf-8"))
        print(f"FastAPI Server Health: {health_data['status']}")
    except Exception as e:
        print(f"Failed to connect to FastAPI Server: {e}")
        return

    # 2. Reset companies to target local mock servers with add_job=true
    test_companies = [
        {
            "name": "Bluesense Mock",
            "url": "http://127.0.0.1:8000/test-careers-bluesense?add_job=true"
        },
        {
            "name": "Infoera Mock",
            "url": "http://127.0.0.1:8000/test-careers-infoera?add_job=true"
        }
    ]
    
    print("\nUpdating companies to mock URLs...")
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/companies",
        data=json.dumps(test_companies).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        resp = urllib.request.urlopen(req)
        updated = json.loads(resp.read().decode("utf-8"))
        print(f"Configured companies: {[c['name'] for c in updated]}")
    except Exception as e:
        print(f"Failed to update companies: {e}")
        return

    # 3. Trigger manual scan
    print("\nTriggering manual scan (/api/check)... This launches Playwright and evaluates jobs via LLM...")
    scan_req = urllib.request.Request("http://127.0.0.1:8000/api/check", method="POST")
    start_time = time.time()
    try:
        resp = urllib.request.urlopen(scan_req, timeout=120)
        result = json.loads(resp.read().decode("utf-8"))
        duration = time.time() - start_time
        print(f"Scan finished in {duration:.2f} seconds.")
        print(f"Scan Results Success: {result.get('success')}")
    except Exception as e:
        print(f"Scan failed: {e}")
        return

    # 4. Fetch suitable jobs
    print("\nFetching suitable jobs from /api/jobs...")
    try:
        resp = urllib.request.urlopen("http://127.0.0.1:8000/api/jobs")
        jobs = json.loads(resp.read().decode("utf-8"))
        print(f"Found {len(jobs)} suitable jobs matching user profile:")
        for idx, job in enumerate(jobs):
            print(f"\n[{idx+1}] Company: {job['company']}")
            print(f"    Title:   {job['title']}")
            print(f"    Location:{job['location']}")
            print(f"    Score:   {job['score']}%")
            print(f"    Reason:  {job['reason']}")
            print(f"    Link:    {job['link']}")
    except Exception as e:
        print(f"Failed to fetch jobs: {e}")

if __name__ == "__main__":
    run_test()
