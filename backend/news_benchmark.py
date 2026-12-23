"""Reproducible CPU benchmark, with optional opt-in local model evaluation."""

from pathlib import Path
import asyncio, json, statistics, sys, time
from impact import classify
from pipeline import ingest, mentions

fixtures = json.loads(Path(__file__).with_name("news_fixtures.json").read_text())


async def quality(model=False):
    tp = fp = fn = missing = correct = 0
    for row in fixtures:
        title = row["title"]
        expected = set(row["assets"])
        if model:
            from newsroom import Article, extract
            from dotenv import load_dotenv

            load_dotenv(Path(__file__).with_name(".env"))
            try:
                result = (await extract(Article(text=title)))["result"]
                predicted = set(result["mentioned_assets"])
                correct += result["event_type"] == row["category"]
            except Exception:
                missing += 1
                predicted = set()
        else:
            predicted = set(mentions(title))
            correct += classify(title) == row["category"]
        tp += len(predicted & expected)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
    return dict(
        model=model,
        examples=len(fixtures),
        unavailable=missing,
        precision=tp / max(tp + fp, 1),
        recall=tp / max(tp + fn, 1),
        f1=2 * tp / max(2 * tp + fp + fn, 1),
        exact_category=correct / len(fixtures),
    )


def benchmark():
    for unique, repeats in ((1000, 1), (1000, 10), (10000, 1)):
        rows = [
            dict(
                title=f"{fixtures[i % len(fixtures)]['title']} {i}",
                published_at=f"2025-01-{i % 28 + 1:02}T00:00:00Z",
            )
            for i in range(unique)
        ] * repeats

        def run():
            begin = time.perf_counter()
            items = ingest(rows, [1 / 6] * 6, [])
            elapsed = time.perf_counter() - begin
            assert len(items) == unique
            return elapsed

        run()
        samples = [run() for _ in range(5)]
        print(
            len(rows),
            unique,
            round(statistics.median(samples), 4),
            round(max(samples), 4),
        )


if __name__ == "__main__":
    print(asyncio.run(quality("--model" in sys.argv)))
    benchmark()
