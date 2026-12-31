import io

import docx
import fakes
import pytest
from app import chunking, config, jobs, knowledge, limits, llm, ranking, resume

CHUNKS = chunking.split(config.KB_FILE.read_text(encoding="utf-8"))


def test_fee_tables_stay_in_one_chunk():
    fees = next(c for c in CHUNKS if c.heading == "3. Our programs and curriculum")
    for text in ("₹20,060", "₹25,000", "₹1,25,000", "Placement Support"):
        assert text in fees.content


def test_each_week_and_story_is_its_own_chunk():
    assert sum("> Week " in c.heading for c in CHUNKS) == 6
    assert sum("Success stories >" in c.heading for c in CHUNKS) == 10  # nine people and an overview
    assert all(len(c.content) < 2600 for c in CHUNKS)


RESUME = """Priya Sample Kumar
Bangalore | +91 98765 43210 | priya.sample@example.com | linkedin.com/in/priyasample
Education: B.E. Computer Science 2021 - 2025
Skills: Python, FastAPI, React, SQL
Experience: Priya built a chatbot with 12000 users. https://github.com/priyasample/bot
"""


def test_personal_details_are_removed_and_facts_are_kept():
    clean = resume.remove_personal_details(RESUME)
    for secret in ("Priya", "Kumar", "98765", "example.com", "linkedin", "github", "priyasample"):
        assert secret.lower() not in clean.lower()
    for fact in ("2021 - 2025", "FastAPI", "12000", "Bangalore"):
        assert fact in clean


def test_word_resume_is_read_and_other_files_are_refused():
    document = docx.Document()
    for line in RESUME.splitlines():
        document.add_paragraph(line)
    file = io.BytesIO()
    document.save(file)
    assert "FastAPI" in resume.extract_text(file.getvalue())
    for bad in (b"MZ program", b"%PDF-broken", b"PK broken"):
        with pytest.raises(resume.ResumeError):
            resume.extract_text(bad)


def portal_jobs(tool=jobs.RESUME_TOOL):
    return jobs.search(tool, "x", server=fakes.portal)


def test_portal_replies_are_read_correctly():
    job = portal_jobs()[1]
    assert job == {"title": "Junior AI Engineer", "company": "NewCo", "location": "Bengaluru, India / Chennai, India",
                   "mode": "", "experience": "0-2 yrs", "skills": ["Python", "FastAPI", "SQL"],
                   "url": "https://alumnx.com/jobs/2"}
    assert portal_jobs()[0]["location"] == "Pune, India"
    [card] = ranking.without_resume(portal_jobs(jobs.KEYWORD_TOOL))
    assert (card["company"], card["reason"]) == ("", "Hybrid · Open to freshers")


def test_ranking_puts_the_fitting_job_first_and_drops_unrelated_jobs():
    ranked = ranking.rank(portal_jobs(), fakes.PROFILE)
    assert [job["title"] for job in ranked] == ["Junior AI Engineer", "Senior Java Architect"]
    assert ranked[0]["score"] == 100
    assert "Not on your resume: Java, Spring" in ranked[1]["reason"]
    assert "more than your resume shows" in ranked[1]["reason"]


def test_asking_for_a_place_keeps_only_jobs_there():
    assert [job["title"] for job in ranking.rank(portal_jobs(), fakes.PROFILE, "Pune")] == ["Senior Java Architect"]
    assert ranking.rank(portal_jobs(), fakes.PROFILE, "remote") == []


def test_keyword_results_put_the_closest_title_first():
    titles = [card["title"] for card in ranking.without_resume(portal_jobs(), "graphic designer")]
    assert titles[0] == "Graphic Designer"


def test_years_are_read_from_different_wordings():
    def job(text):
        return {"experience": text, "title": ""}
    assert ranking.years_asked(job("2-4 years")) == (2, 4)
    assert ranking.years_asked(job("5+ yrs")) == (5, None)
    assert ranking.years_asked(job("Freshers welcome")) == (0, 1)
    assert ranking.years_asked(job("")) is None


def test_post_job_can_never_be_called():
    with pytest.raises(PermissionError):
        jobs.search("post_job", "x", server=fakes.portal)
    assert fakes.posted == []


def test_company_name_does_not_hide_the_real_question():
    assert knowledge.search_words("When is TA support available at Alumnx AI Labs?") == "When is TA support available?"
    assert knowledge.search_words("What is Alumnx AI Labs?") == "What is Alumnx AI Labs?"
    assert knowledge.source_name("3. Programs > Curriculum > Week 2") == "Curriculum, Week 2"
    assert knowledge.source_name("5. Projects") == "5. Projects"


def test_sliding_window():
    window = limits.SlidingWindow(2, 60)
    assert window.wait_time("a") == window.wait_time("a") == window.wait_time("b") == 0
    assert 0 < window.wait_time("a") <= 60


def test_short_outages_are_retried_and_wrong_keys_are_not(monkeypatch):
    class Failure(Exception):
        def __init__(self, code):
            self.code = code
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    results = [Failure(429), Failure(None), "answer"]

    def request():
        result = results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result
    assert llm._call(request) == "answer"
    results[:] = [Failure(401), "never reached"]
    with pytest.raises(llm.AssistantUnavailable):
        llm._call(request)
    assert results == ["never reached"]
