import re
from datetime import datetime, timezone


class StartupScorer:
    def __init__(self, config):
        self.config = config
        self.roles = [r.lower() for r in config["hiring"]["roles"]]
        self.keywords = [k.lower() for k in config["search"]["keywords"]]
        self.weights = config["scoring"]["weights"]

    def score(self, account, tweets, hiring_tweets) -> dict:
        breakdown = {
            "hiring_signals":       self._score_hiring(hiring_tweets, account),
            "activity":             self._score_activity(tweets),
            "profile_completeness": self._score_profile(account),
            "growth_signals":       self._score_growth(account),
        }
        total = sum(breakdown[k] * self.weights[k] for k in breakdown)
        breakdown["total"] = round(total, 1)
        return breakdown

    def _score_hiring(self, hiring_tweets, account) -> float:
        score = 0
        if hiring_tweets:
            score += min(70, len(hiring_tweets) * 20)
        bio = (account.get("description") or "").lower()
        if any(w in bio for w in ["hiring", "we're growing", "join us", "join our team", "open roles"]):
            score += 30
        return min(100, score)

    def _score_activity(self, tweets) -> float:
        if not tweets:
            return 0.0

        latest = tweets[0].get("created_at", "")
        if latest:
            days_ago = (datetime.now(timezone.utc) -
                        datetime.fromisoformat(latest.replace("Z", "+00:00"))).days
            recency = max(0, 100 - days_ago * 5)
        else:
            recency = 0

        frequency = min(100, len(tweets) * 5)

        total_eng = sum(
            t.get("public_metrics", {}).get("like_count", 0) +
            t.get("public_metrics", {}).get("retweet_count", 0)
            for t in tweets
        )
        avg_eng = total_eng / len(tweets)
        engagement = min(100, avg_eng * 2)

        return round((recency * 0.4) + (frequency * 0.3) + (engagement * 0.3), 1)

    def _score_profile(self, account) -> float:
        score = 0
        bio = account.get("description") or ""
        entities = account.get("entities") or {}
        m = account.get("public_metrics") or {}

        if bio:                                             score += 25
        if entities.get("urls"):                            score += 25
        if account.get("location"):                         score += 15
        if m.get("followers_count", 0) > 500:               score += 20
        if any(kw in bio.lower() for kw in self.keywords):  score += 15

        return min(100, score)

    def _score_growth(self, account) -> float:
        score = 0
        m = account.get("public_metrics") or {}
        followers = m.get("followers_count", 0)
        following = m.get("following_count", 1)

        if 200 <= followers <= 10000:   score += 30
        elif 10001 <= followers <= 50000: score += 15

        ratio = followers / max(following, 1)
        if 0.3 <= ratio <= 5:           score += 20

        created = account.get("created_at", "")
        if created:
            age_years = (datetime.now(timezone.utc) -
                         datetime.fromisoformat(created.replace("Z", "+00:00"))).days / 365
            if age_years <= 2:   score += 30
            elif age_years <= 4: score += 20
            elif age_years <= 6: score += 10

        tweets_count = m.get("tweet_count", 0)
        if 50 <= tweets_count <= 5000:  score += 20

        return min(100, score)

    def passes_filters(self, account) -> bool:
        f = self.config["filters"]
        m = account.get("public_metrics") or {}
        followers = m.get("followers_count", 0)

        if followers < f["min_followers"]:   return False
        if followers > f["max_followers"]:   return False

        if f.get("must_have_website"):
            entities = account.get("entities") or {}
            if not entities.get("urls"):     return False

        created = account.get("created_at", "")
        if created and f.get("account_age_max_years"):
            age = (datetime.now(timezone.utc) -
                   datetime.fromisoformat(created.replace("Z", "+00:00"))).days / 365
            if age > f["account_age_max_years"]: return False

        return True

    @staticmethod
    def extract_employee_estimate(bio: str):
        """Try to pull headcount from bio text."""
        patterns = [
            r'(\d+)\s*(?:person|people|member|employee|engineer)',
            r'team of (\d+)',
            r'(\d+)-person',
            r'(\d+)\s*(?:folks|humans)',
        ]
        for p in patterns:
            m = re.search(p, (bio or "").lower())
            if m:
                return int(m.group(1))
        return None
