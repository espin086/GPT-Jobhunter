"""Preview a title search in the daily US feed, optionally importing through the SQLite loader."""

import argparse

import requests

FEED_URL = "https://api.thejobsapi.com/v1/demo/jobs"


def posting(job):
    """Map one feed entry to the fields consumed by check_and_upload_to_db."""
    salary = job.get("salary") or {}
    locations = job.get("locations") or []
    location = locations[0] if len(locations) == 1 else {}
    remote = job.get("remote")
    return {
        "title": job["title"],
        "company": job["organization"],
        "date": job.get("posted_at"),
        "description": job.get("description_text"),
        "job_apply_link": job.get("apply_url") or job["url"],
        "apply_options": job["url"],
        "job_offer_expiration_date": job.get("valid_through"),
        "job_type": ", ".join(job.get("employment_types") or []),
        "job_is_remote": {True: "Remote", False: "Not Remote"}.get(remote),
        "city": location.get("city"),
        "state": location.get("state"),
        "country": job["country"],
        "salary_low": salary.get("min"),
        "salary_high": salary.get("max"),
        "salary_currency": salary.get("currency"),
        "salary_period": salary.get("period"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title", help="Job title to search for (up to ten results)")
    parser.add_argument(
        "--save",
        action="store_true",
        help="Load into the configured database. May use OpenAI credits for embeddings.",
    )
    args = parser.parse_args(argv)
    if not args.title.strip():
        parser.error("Enter a job title")

    try:
        response = requests.get(
            FEED_URL, params={"title": args.title.strip(), "limit": 10}, timeout=15
        )
        response.raise_for_status()
        jobs = response.json()["jobs"]
    except (requests.RequestException, KeyError, TypeError) as exc:
        parser.error(f"Could not read the US feed: {exc}")

    if not isinstance(jobs, list):
        parser.error("Expected a list of jobs in the US feed")
    rows = [
        posting(job)
        for job in jobs
        if isinstance(job, dict)
        and job.get("country") == "US"
        and job.get("title")
        and job.get("organization")
        and job.get("url")
    ]
    if not rows:
        print("No matches in today's US feed. Try a broader title.")
        return
    for row in rows:
        print(f"{row['title']} — {row['company']}\n{row['apply_options']}")

    if args.save:
        from jobhunter import config
        from jobhunter.load import add_primary_key
        from jobhunter.SQLiteHandler import (
            check_and_upload_to_db,
            create_db_if_not_there,
        )

        create_db_if_not_there(config.DATABASE)
        check_and_upload_to_db(add_primary_key(rows))


if __name__ == "__main__":
    main()
