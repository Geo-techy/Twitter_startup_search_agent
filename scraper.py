import os, time, random, requests
from dotenv import load_dotenv

load_dotenv()

BEARER = os.getenv("X_BEARER_TOKEN")
HEADERS = {"Authorization": f"Bearer {BEARER}"}
BASE = "https://api.twitter.com/2"


def human_delay(a=1.5, b=4.0):
    time.sleep(random.uniform(a, b))


def safe_get(url, params=None, retry=1):
    try:
        r = requests.get(url, headers=HEADERS, params=params, timeout=10)
        if r.status_code == 429:
            wait = int(r.headers.get("x-rate-limit-reset", time.time() + 900)) - int(time.time()) + 5
            print(f"  [rate limit] sleeping {wait}s ...")
            time.sleep(max(wait, 60))
            return safe_get(url, params, retry - 1) if retry > 0 else None
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  [error] {e}")
        return None


def search_startup_accounts(config):
    """Search X for startup-like accounts via keywords + hashtags."""
    seen, accounts = set(), []
    terms = config["search"]["keywords"] + config["search"]["hashtags"]

    for term in terms:
        query = f'"{term}" -is:retweet lang:en'
        data = safe_get(f"{BASE}/tweets/search/recent", params={
            "query": query,
            "max_results": 100,
            "expansions": "author_id",
            "user.fields": "name,username,description,public_metrics,entities,location,created_at,url",
            "tweet.fields": "created_at,public_metrics",
        })
        if not data:
            continue

        for user in data.get("includes", {}).get("users", []):
            if user["id"] not in seen:
                seen.add(user["id"])
                accounts.append(user)

        if len(accounts) >= config["search"]["max_accounts"]:
            break
        human_delay()

    print(f"  Found {len(accounts)} unique accounts")
    return accounts[:config["search"]["max_accounts"]]


def get_user_tweets(user_id, max_results=20):
    data = safe_get(f"{BASE}/users/{user_id}/tweets", params={
        "max_results": max_results,
        "tweet.fields": "created_at,public_metrics",
        "exclude": "retweets,replies",
    })
    human_delay(1, 2)
    return (data or {}).get("data", [])


def get_hiring_tweets(username, roles):
    role_q = " OR ".join(f'"{r}"' for r in roles[:3])
    query = f"(from:{username}) ({role_q} OR #hiring OR #wearehiring)"
    data = safe_get(f"{BASE}/tweets/search/recent", params={
        "query": query,
        "max_results": 10,
        "tweet.fields": "created_at,text",
    })
    human_delay(1, 2)
    return (data or {}).get("data", [])
