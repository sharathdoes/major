import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import django


ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
sys.path.insert(0, str(BACKEND_DIR))
django.setup()

from django.db import connection  # noqa: E402
from rest_framework.test import APIRequestFactory  # noqa: E402

from aiagent.views import ChatAPIView  # noqa: E402


def normalize_number(text: str) -> str:
    cleaned = str(text).strip().replace(",", "").replace("$", "")
    match = re.findall(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return cleaned
    value = match[-1]
    if "." in value:
        try:
            numeric = float(value)
            if numeric.is_integer():
                return str(int(numeric))
            return str(numeric).rstrip("0").rstrip(".")
        except ValueError:
            return value
    return value


def extract_gold(answer_text: str) -> str:
    answer_text = str(answer_text)
    match = re.search(r"####\s*([^\n]+)", answer_text)
    raw = match.group(1) if match else answer_text
    return normalize_number(raw)


def extract_prediction(reply: str) -> str:
    patterns = [
        r"ANSWER:\s*([^\n]+)",
        r"####\s*([^\n]+)",
        r"\banswer is\s*([^\n.]+)",
        r"\bfinal answer\s*[:\-]?\s*([^\n.]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, reply, flags=re.IGNORECASE)
        if match:
            candidate = normalize_number(match.group(1))
            if re.search(r"-?\d+(?:\.\d+)?", candidate):
                return candidate
    return normalize_number(reply)


def load_rows(dataset_path: Path) -> list[dict]:
    if dataset_path.suffix.lower() == ".jsonl":
        rows = []
        with dataset_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    with dataset_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("data", "rows", "items", "examples", "problems"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError(f"Unsupported dataset structure in {dataset_path}")


def find_question(row: dict, field: str | None) -> str:
    if field and row.get(field):
        return str(row[field])
    for candidate in ("question", "problem", "prompt", "input"):
        if row.get(candidate):
            return str(row[candidate])
    raise KeyError(f"Could not find a question field in row: {row.keys()}")


def find_answer(row: dict, field: str | None) -> str:
    if field and row.get(field) is not None:
        return str(row[field])
    for candidate in ("answer", "gold_answer_raw", "gold", "target", "output"):
        if row.get(candidate) is not None:
            return str(row[candidate])
    raise KeyError(f"Could not find an answer field in row: {row.keys()}")


def run_eval(args: argparse.Namespace) -> dict:
    rows = load_rows(Path(args.dataset))
    if args.limit:
        rows = rows[: args.limit]

    factory = APIRequestFactory()
    view = ChatAPIView.as_view()
    results = []
    matched = 0

    for i, row in enumerate(rows, start=1):
        question = find_question(row, args.question_field)
        gold_text = find_answer(row, args.answer_field)
        gold = extract_gold(gold_text)

        started = time.time()
        request = factory.post(
            "/api/chat/",
            {"message": question, "retrieval_mode": args.retrieval_mode},
            format="json",
        )
        response = view(request)
        elapsed = round(time.time() - started, 2)

        data = getattr(response, "data", {})
        reply = data.get("reply", "")
        predicted = extract_prediction(reply)
        is_match = predicted == gold
        matched += int(is_match)

        results.append(
            {
                "sample_number": i,
                "gold": gold,
                "predicted": predicted,
                "matched": is_match,
                "status_code": getattr(response, "status_code", None),
                "rag_used": data.get("rag_used", False),
                "retrieval_mode": data.get("retrieval_mode", args.retrieval_mode),
                "elapsed_sec": elapsed,
                "question": question,
                "reply_preview": reply[:500],
                "error": data.get("error"),
            }
        )

        print(
            f"[{i:04d}/{len(rows):04d}] gold={gold} pred={predicted} "
            f"matched={is_match} status={getattr(response, 'status_code', None)} "
            f"elapsed={elapsed}s"
        )
        checkpoint = {
            "source_file": str(Path(args.dataset).resolve()),
            "sample_count": len(rows),
            "attempted": i,
            "retrieval_mode": args.retrieval_mode,
            "question_field": args.question_field,
            "answer_field": args.answer_field,
            "matched": matched,
            "accuracy_like": round(matched / i, 4) if i else 0,
            "results": results,
        }
        Path(args.output).write_text(json.dumps(checkpoint, indent=2), encoding="utf-8")
        connection.close()

    report = {
        "source_file": str(Path(args.dataset).resolve()),
        "sample_count": len(rows),
        "retrieval_mode": args.retrieval_mode,
        "question_field": args.question_field,
        "answer_field": args.answer_field,
        "matched": matched,
        "accuracy_like": round(matched / len(rows), 4) if rows else 0,
        "results": results,
    }
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate chat API on a dataset.")
    parser.add_argument("--dataset", required=True, help="Path to .jsonl or .json dataset")
    parser.add_argument("--output", required=True, help="Path to write evaluation report JSON")
    parser.add_argument("--question-field", default=None, help="Question field name")
    parser.add_argument("--answer-field", default=None, help="Answer field name")
    parser.add_argument(
        "--retrieval-mode",
        default=os.getenv("RAG_MODE", "auto"),
        choices=["auto", "off", "standard", "hyde", "merged"],
        help="RAG retrieval mode",
    )
    parser.add_argument("--limit", type=int, default=None, help="Optional sample limit")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    report = run_eval(args)
    output_path = Path(args.output)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved report to {output_path.resolve()}")
    print(
        f"Matched {report['matched']} / {report['sample_count']} "
        f"({report['accuracy_like']:.2%})"
    )
