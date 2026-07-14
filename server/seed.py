"""M0 seed entrypoint. M1 adds PDF ingestion and optional arXiv fetching."""

from pathlib import Path


def main() -> None:
    papers = sorted(Path("seed/papers").glob("*.pdf"))
    print(f"Seed skeleton found {len(papers)} PDF(s) in seed/papers.")
    for paper in papers:
        print(f" - {paper.name}")
    print("No records created: source ingestion lands in M1.")


if __name__ == "__main__":
    main()
