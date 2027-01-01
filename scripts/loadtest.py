"""Fill a pool of a running server with made-up resumes and rank it as many users at once.

    cmatch serve --pools-file <temporary file> --port 8010
    python scripts/loadtest.py --url http://127.0.0.1:8010 --resumes 5000 --users 20

Every ranking uses a different job description, so none is answered from the cache. The pool is
deleted at the end unless --keep is given.
"""

from __future__ import annotations

import argparse
import io
import random
import statistics
import threading
import time

import httpx

ROLES = {
    "Python developer": "Python Django Flask PostgreSQL REST pytest Celery Redis AWS Docker",
    "Network administrator": "Cisco routers switches firewalls VPN VLAN CCNA BGP monitoring DNS",
    "Front end developer": "React JavaScript CSS HTML accessibility Figma TypeScript webpack Sass",
    "Database administrator": "Oracle SQL Server PL/SQL backup recovery tuning replication ETL",
    "Security analyst": "SIEM Splunk incident response vulnerability scanning CISSP policy audit",
    "Project manager": "budget schedule stakeholders Scrum PMP risk planning reporting Jira",
    "Java developer": "Java Spring Hibernate Maven JUnit microservices Kafka Tomcat SOAP",
    "Systems administrator": "Linux Windows Server Active Directory VMware PowerShell patching",
}
VERBS = "Built Maintained Improved Designed Tested Documented Migrated Automated Led Reviewed"
THINGS = "billing system,customer portal,internal tools,data centre,mobile app,reporting service"


def make_text(rng: random.Random, words: int) -> str:
    role, skills = rng.choice(list(ROLES.items()))
    lines = [f"Candidate {rng.randrange(10**9)}", role, "Skills: " + skills]
    count = 0
    while count < words:
        line = (
            f"{rng.choice(VERBS.split())} the {rng.choice(THINGS.split(','))} with "
            f"{', '.join(rng.sample(skills.split(), 3))} for a team of {rng.randrange(2, 40)}, "
            f"project {rng.randrange(10**5)}."
        )
        lines.append(line)
        count += len(line.split())
    return "\n".join(lines)


def make_docx(text: str) -> bytes:
    from docx import Document

    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_job(rng: random.Random) -> str:
    role, skills = rng.choice(list(ROLES.items()))
    wanted = ", ".join(rng.sample(skills.split(), 5))
    return f"{role} wanted, reference {rng.randrange(10**9)}. You know {wanted}. " * 4


def make_filters(rng: random.Random, keywords: int) -> dict:
    """Two nice-to-haves for each must-have, which is met by any of three skills."""
    skills = " ".join(ROLES.values()).split()
    return {
        "must": [" or ".join(rng.sample(skills, 3)) for _ in range(keywords // 3)],
        "nice": rng.sample(skills, keywords - keywords // 3),
    }


def rank_as_users(
    url: str, pool: str, users: int, seconds: float, keywords: int = 0
) -> list[float]:
    """Seconds per ranking, with every user sending the next one as soon as they have a result."""
    durations: list[float] = []
    errors: list[str] = []
    end = time.perf_counter() + seconds

    def user(seed: int) -> None:
        rng = random.Random(seed)
        with httpx.Client(base_url=url, timeout=60) as client:
            while time.perf_counter() < end:
                start = time.perf_counter()
                wanted = {"job_description": make_job(rng), "filters": make_filters(rng, keywords)}
                answer = client.post(f"/api/pools/{pool}/rank", json=wanted)
                durations.append(time.perf_counter() - start)
                if answer.status_code != 200:
                    errors.append(f"{answer.status_code} {answer.text[:100]}")

    threads = [threading.Thread(target=user, args=(time.time_ns() + n,)) for n in range(users)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if errors:
        print(f"  {len(errors)} errors, for example: {errors[0]}")
    return durations


def report(label: str, durations: list[float], seconds: float) -> None:
    cuts = statistics.quantiles(durations, n=100)
    print(
        f"{label}: {len(durations)} rankings, {len(durations) / seconds:.0f} per second, "
        f"half under {cuts[49] * 1000:.0f} ms, 95% under {cuts[94] * 1000:.0f} ms, "
        f"slowest {max(durations) * 1000:.0f} ms"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument("--resumes", type=int, default=5000)
    parser.add_argument("--words", type=int, default=700, help="length of each resume")
    parser.add_argument("--docx", type=float, default=0.2, help="share of DOCX files")
    parser.add_argument("--users", type=int, default=20)
    parser.add_argument("--seconds", type=float, default=10, help="for each measurement")
    parser.add_argument("--keywords", type=int, default=5, help="filters of the last rankings")
    parser.add_argument("--keep", action="store_true", help="do not delete the pool")
    args = parser.parse_args()

    rng = random.Random(1)
    files = []
    for number in range(args.resumes):
        text = make_text(rng, args.words)
        if rng.random() < args.docx:
            files.append((f"{number}.docx", make_docx(text)))
        else:
            files.append((f"{number}.txt", text.encode()))

    with httpx.Client(base_url=args.url, timeout=60) as client:
        pool = client.post("/api/pools", json={"name": "Load test", "days": 1}).json()["id"]
        try:
            start = time.perf_counter()
            for first in range(0, len(files), 100):
                batch = [("files", file) for file in files[first : first + 100]]
                client.post(f"/api/pools/{pool}/resumes", files=batch).raise_for_status()
            print(f"Uploaded {len(files)} resumes in {time.perf_counter() - start:.1f} s")

            def progress() -> dict:
                return client.get(f"/api/pools/{pool}").json()

            while progress()["ready"] == 0:
                time.sleep(0.1)
            during = rank_as_users(args.url, pool, args.users, args.seconds)
            still_adding = progress()["waiting"]
            report(f"While adding, {args.users} users", during, args.seconds)
            print(f"  {still_adding} resumes were still waiting at the end of that")
            while progress()["waiting"]:
                time.sleep(0.2)
            print(f"All {progress()['ready']} ready after {time.perf_counter() - start:.1f} s")
            for users in (1, args.users):
                durations = rank_as_users(args.url, pool, users, args.seconds)
                report(f"Finished pool, {users} users", durations, args.seconds)
                durations = rank_as_users(args.url, pool, users, args.seconds, args.keywords)
                report(f"  with {args.keywords} keywords", durations, args.seconds)
        finally:
            if not args.keep:
                client.delete(f"/api/pools/{pool}")


if __name__ == "__main__":
    main()
