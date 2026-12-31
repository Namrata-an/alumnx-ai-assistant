"""Re-ranks jobs in plain code: free, repeatable and easy to explain.

score = 60% skills + 25% experience + 15% location
"""
import re

WEIGHTS = {"skills": 0.60, "experience": 0.25, "location": 0.15}
UNKNOWN = 0.5  # the job does not say, so it neither helps nor hurts

ALIASES = {
    "js": "javascript", "ts": "typescript", "reactjs": "react", "react.js": "react", "nodejs": "node.js",
    "node": "node.js", "postgres": "postgresql", "k8s": "kubernetes", "ml": "machine learning",
    "llms": "llm", "rest apis": "rest api", "large language models": "llm", "generative ai": "genai", "gen ai": "genai",
    "restful apis": "rest api", "amazon web services": "aws",
    "retrieval-augmented generation": "rag", "retrieval augmented generation": "rag",
}
CITIES = {"bengaluru": "bangalore", "gurugram": "gurgaon", "new delhi": "delhi"}


def _skill(name):
    name = re.sub(r"\s*\(.*?\)", "", name).strip().lower()
    return ALIASES.get(name, name)


def _skills_score(job, skills):
    asked = {_skill(skill) for skill in job["skills"]}
    if not asked:
        return UNKNOWN, []
    matched = [skill for skill in skills if _skill(skill) in asked]
    return len({_skill(skill) for skill in matched}) / len(asked), matched


def years_asked(job):
    """Return (minimum, maximum) years, or None if the job does not say."""
    text = f"{job['experience']} {job['title']}".lower()
    if found := re.search(r"(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years|yrs|year|yr)", text):
        return int(found[1]), int(found[2])
    if found := re.search(r"(\d{1,2})\s*\+?\s*(?:years|yrs|year|yr)", text):
        return int(found[1]), None
    if re.search(r"\b(fresher|freshers|intern|internship|entry[- ]level|graduate trainee)\b", text):
        return 0, 1
    return None


def _experience_score(asked, years):
    if asked is None:
        return UNKNOWN
    low, high = asked
    if years < low:
        return max(0, 1 - (low - years) / 3)
    return 0.6 if high is not None and years > high + 2 else 1


def _city(text):
    text = text.lower()
    for name, usual in CITIES.items():
        text = text.replace(name, usual)
    return text


def _in_place(job, wanted):
    place, wanted = _city(f"{job['location']} {job['mode']}"), _city(wanted).split(",")[0].strip()
    return "remote" in place if "remote" in wanted else wanted in place


def _location_score(job, home):
    if _in_place(job, "remote"):
        return 1
    if not job["location"] or not home:
        return UNKNOWN
    return 1 if _in_place(job, home) else 0.2


def rank(jobs, profile, preferred_location="", limit=5):
    """If the user asked for a place, only jobs in that place are kept."""
    years = float(profile.get("years_experience") or 0)
    home = preferred_location or profile.get("location") or ""
    ranked = []
    for job in jobs:
        if preferred_location and not _in_place(job, preferred_location):
            continue
        skills, matched = _skills_score(job, profile.get("skills") or [])
        if not matched:
            continue  # nothing in common with the resume
        parts = {"skills": skills, "experience": _experience_score(years_asked(job), years),
                 "location": _location_score(job, home)}
        ranked.append(_card(job, _reason(job, matched, years),
                            round(100 * sum(WEIGHTS[name] * value for name, value in parts.items()))))
    return sorted(ranked, key=lambda job: -job["score"])[:limit]


def without_resume(jobs, phrase="", limit=5):
    """Jobs whose title has the most words of the search phrase come first."""
    words = set(re.findall(r"\w+", phrase.lower()))
    jobs = sorted(jobs, key=lambda job: -len(words & set(re.findall(r"\w+", job["title"].lower()))))
    return [_card(job, " · ".join(part for part in (job["mode"].capitalize(), _experience(job)) if part))
            for job in jobs[:limit]]


def _card(job, reason, score=None):
    return {"title": job["title"], "company": job["company"], "location": job["location"],
            "url": job["url"], "score": score, "reason": reason}


def _experience(job):
    text = job["experience"]
    return "Open to freshers" if text.lower() == "fresher" else f"Asks for {text}" if text else ""


def _reason(job, matched, years):
    known = {_skill(skill) for skill in matched}
    missing = [skill for skill in job["skills"] if _skill(skill) not in known]
    parts = ["Matches your " + ", ".join(dict.fromkeys(matched))]
    if missing:
        parts.append("Not on your resume: " + ", ".join(missing))
    if _experience(job):
        asked = years_asked(job)
        parts.append(_experience(job) + (", more than your resume shows" if asked and years < asked[0] else ""))
    return " · ".join(parts)
