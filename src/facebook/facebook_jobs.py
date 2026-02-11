import requests
import json
import os
from datetime import datetime

# Constants
BASE_URL = "https://www.metacareers.com/graphql"
PAYLOAD = "av=0&__user=0&__a=1&__req=3&__hs=20391.BP%3ADEFAULT.2.0...0&dpr=1&__ccg=EXCELLENT&__rev=1029161758&__s=miok2i%3Av98yn4%3Ae6a4n8&__hsi=7567081233911964768&__dyn=7xeUmwkHg7ebwKBAg5S1Dxu13wqovzEdEc8uxa1twYwJw5ux609vCwjE1EE2Cwooa81VohwnU14E9k2C0iK0D82Ixe0DopyE3bwkE5G0zE5W0HU15o2syES4E3PwbS1Lwqo3cwio6O1FxG0lW1TwmU3yw5Pwd6&__hsdp=gJ8wP2bkSF8pxKokONoAk4y0xAwUgWu4oKi2a1gwdB0to1MU0Pa6Uho6C0Eo5WUbE9o4xuaxy6rBAa17w1bB0&__hblp=0Vwau1qw5Czo0wu0h609Sw52wt80DK0mC0hK0eyw-w14y0sG0jq02xy0nW072o1Mo3JwsE0joxqlqwr4022e0u-&lsd=AdGkFjFDkaM&jazoest=2938&__spin_r=1029161758&__spin_b=trunk&__spin_t=1761848394&__jssesw=1&fb_api_caller_class=RelayModern&fb_api_req_friendly_name=CareersJobSearchResultsV3DataQuery&server_timestamps=true&variables=%7B%22search_input%22%3A%7B%22q%22%3A%22software%22%2C%22divisions%22%3A%5B%5D%2C%22offices%22%3A%5B%22Remote%2C%20US%22%2C%22Foster%20City%2C%20CA%22%2C%22Sunnyvale%2C%20CA%22%2C%22Fremont%2C%20CA%22%2C%22San%20Francisco%2C%20CA%22%2C%22Burlingame%2C%20CA%22%2C%22Sausalito%2C%20CA%22%2C%22San%20Mateo%2C%20CA%22%2C%22Newark%2C%20CA%22%2C%22Mountain%20View%2C%20CA%22%2C%22Menlo%20Park%2C%20CA%22%5D%2C%22roles%22%3A%5B%22Full%20time%20employment%22%5D%2C%22leadership_levels%22%3A%5B%5D%2C%22saved_jobs%22%3A%5B%5D%2C%22saved_searches%22%3A%5B%5D%2C%22sub_teams%22%3A%5B%5D%2C%22teams%22%3A%5B%5D%2C%22is_leadership%22%3Afalse%2C%22is_remote_only%22%3Afalse%2C%22sort_by_new%22%3Atrue%2C%22results_per_page%22%3Anull%7D%7D&doc_id=24330890369943030"
JOB_URL = "https://www.metacareers.com/jobs/{job_id}/"
VISITED_FILE = "./facebook_jobs_visited.json"
RESULTS_FILE = "./facebook_last_results.txt"


# Util: Load visited job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

# Util: Save visited job IDs
def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

# Util: Fetch jobs from API
def fetch_jobs():
    print(f"Fetching jobs from Meta Careers API...")
    headers = {
        "accept": "*/*",
        "accept-language": "en-US,en;q=0.9",
        "content-type": "application/x-www-form-urlencoded",
        "cookie": "datr=M6oDaUbQFDf7AuGybhrknUo0; wd=1361x924",
        "origin": "https://www.metacareers.com",
        "priority": "u=1, i",
        "referer": "https://www.metacareers.com/jobs?q=software&roles[0]=Full%20time%20employment&sort_by_new=true&offices[0]=Remote%2C%20US&offices[1]=Foster%20City%2C%20CA&offices[2]=Sunnyvale%2C%20CA&offices[3]=Fremont%2C%20CA&offices[4]=San%20Francisco%2C%20CA&offices[5]=Burlingame%2C%20CA&offices[6]=Sausalito%2C%20CA&offices[7]=San%20Mateo%2C%20CA&offices[8]=Newark%2C%20CA&offices[9]=Mountain%20View%2C%20CA&offices[10]=Menlo%20Park%2C%20CA",
        "sec-ch-ua": '"Microsoft Edge";v="141", "Not?A_Brand";v="8", "Chromium";v="141"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36 Edg/141.0.0.0",
        "x-asbd-id": "359341",
        "x-fb-friendly-name": "CareersJobSearchResultsV3DataQuery",
        "x-fb-lsd": "AdGkFjFDkaM"
    }
    try:
        resp = requests.post(BASE_URL, data=PAYLOAD, headers=headers)
        #print(f"Response status code: {resp.status_code}")
        if resp.status_code != 200:
            print(f"Response text: {resp.text[:500]}")
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
        if hasattr(e.response, 'text'):
            print(f"Response content: {e.response.text[:500]}")
        raise

# Util: Extract jobs from API response
def extract_jobs(response):
    try:
        all_jobs = response.get("data", {}).get("job_search_with_featured_jobs", {}).get("all_jobs", [])
        return all_jobs
    except (KeyError, AttributeError):
        return []

# Util: Classify jobs
def classify_jobs(jobs):
    print(f"Classifying {len(jobs)} new jobs...")
    remote = []
    in_person_bay_area = []
    non_sde = []
    
    for job in jobs:
        title = job.get("title", "")
        locations = job.get("locations", [])
        job_id = job.get("id")
        
        # Check if it's a manager role or doesn't have both 'software' and 'engineer'
        title_lower = title.lower()
        is_leadership = "manager" in title_lower or "leadership" in title_lower
        has_software_and_engineer = "software" in title_lower and "engineer" in title_lower
        
        if is_leadership or not has_software_and_engineer:
            non_sde.append(job)
        elif "Remote, US" in locations:
            remote.append(job)
        else:
            in_person_bay_area.append(job)
    
    print("Classification complete.")
    return remote, in_person_bay_area, non_sde

# Util: Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

# Main logic
def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    
    # Fetch jobs from API
    response = fetch_jobs()
    jobs = extract_jobs(response)
    
    if not jobs:
        print("No jobs returned from API.")
        return
    
    print(f"Fetched {len(jobs)} jobs from API.")
    
    # Filter out already visited jobs
    visited_ids = set(visited.keys())
    new_jobs = [job for job in jobs if job.get("id") not in visited_ids]
    
    print(f"Found {len(new_jobs)} new jobs.")
    
    # Print and classify new jobs
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        remote, in_person, non_sde = classify_jobs(new_jobs)
        
        def print_jobs(title, found_jobs):
            if not found_jobs:
                return
            print(f"\n{title}:")
            output_lines.append(f"<b>\n{title}:</b>")
            for job in found_jobs:
                job_url = JOB_URL.format(job_id=job['id'])
                line = f"{job['title']} : {job_url}"
                print(line)
                output_lines.append(line)
        
        # Print in order: Remote, In Person Bay Area, Non SDE
        print_jobs("Remote", remote)
        print_jobs("In Person Bay Area", in_person)
        # Commenting out Non SDE jobs to reduce noise
        # print_jobs("Potential Non SDE", non_sde)

    # Save results to file
    save_results_to_file("\n".join(output_lines), RESULTS_FILE)

    # Update visited file
    print(f"Updating visited jobs file with {len(new_jobs)} new job(s)...")
    now = datetime.now().isoformat()
    for job in new_jobs:
        jid = job["id"]
        if jid not in visited:
            visited[jid] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print("Visited jobs file updated.")
    print("Done.")

if __name__ == "__main__":
    main()
