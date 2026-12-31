"""Checks the Gemini key and the jobs link without printing either.

Usage, from the backend folder:  python -m app.check
"""
import sys

from . import jobs, llm

sys.stdout.reconfigure(encoding="utf-8")


def main():
    usage = llm.Usage()
    try:
        print("Gemini chat:", llm.generate(usage, "check", "Reply with the word: ready").text)
        print("Gemini embedding size:", len(llm.embed(usage, "check", "hello")))
    except llm.AssistantUnavailable as error:
        print("Gemini:", error, "| cause:", type(error.__cause__).__name__, getattr(error.__cause__, "code", ""))
    try:
        found = jobs.search(jobs.KEYWORD_TOOL, "AI Engineer")
        print(f"Alumnx Jobs: {len(found)} jobs found")
        for job in found[:3]:
            print("  ", {key: str(value)[:80] for key, value in job.items()})
    except jobs.JobsUnavailable as error:
        print("Alumnx Jobs:", error)


main()
