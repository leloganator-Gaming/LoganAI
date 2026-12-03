"""Évaluation empirique des synthèses générées par LoganAI.

Les scores lexicaux sont des indicateurs de comparaison, pas une preuve de vérité.
Le rapport conserve les sorties brutes pour inspection humaine.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

import torch

from .model import LoganLanguageModel
from .synthesis_inference import generate_summary
from .synthesis_training import DEFAULT_CHECKPOINT, DEFAULT_VALIDATION, SYNTHESIS_CONFIG, load_examples


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-zàâçéèêëîïôùûüÿœæ]+|\d+(?:[.,]\d+)?", text.lower())


def rouge_l_f1(reference: str, candidate: str) -> float:
    left, right = tokens(reference), tokens(candidate)
    if not left or not right:
        return 0.0
    previous = [0] * (len(right) + 1)
    for token in left:
        current = [0]
        for index, other in enumerate(right, 1):
            current.append(previous[index - 1] + 1 if token == other else max(previous[index], current[-1]))
        previous = current
    lcs = previous[-1]
    precision, recall = lcs / len(right), lcs / len(left)
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def lexical_scores(reference: str, candidate: str) -> dict[str, float]:
    ref, hyp = Counter(tokens(reference)), Counter(tokens(candidate))
    overlap = sum((ref & hyp).values())
    precision = overlap / sum(hyp.values()) if hyp else 0.0
    recall = overlap / sum(ref.values()) if ref else 0.0
    return {
        "token_precision": precision,
        "token_recall": recall,
        "rouge_l_f1": rouge_l_f1(reference, candidate),
    }


def unsupported_numbers(document: str, summary: str) -> list[str]:
    source_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", document))
    summary_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", summary))
    return sorted(summary_numbers - source_numbers)


def evaluate_checkpoint(checkpoint: Path, validation_path: Path, output_path: Path,
                        max_new_tokens: int = 120) -> dict:
    if not checkpoint.exists():
        raise FileNotFoundError(f"Checkpoint absent : {checkpoint}")
    examples = load_examples(validation_path)
    torch.manual_seed(73)
    model = LoganLanguageModel(SYNTHESIS_CONFIG)
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True))
    model.eval()
    rows = []
    for index, item in enumerate(examples, 1):
        generated = generate_summary(model, item["document"], max_new_tokens=max_new_tokens)
        scores = lexical_scores(item["summary"], generated)
        unsupported = unsupported_numbers(item["document"], generated)
        rows.append({
            "example": index,
            "reference": item["summary"],
            "generated": generated,
            **scores,
            "unsupported_numbers": unsupported,
            "summary_chars": len(generated),
            "reference_chars": len(item["summary"]),
            "nonempty": bool(generated.strip()),
        })

    count = max(1, len(rows))
    report = {
        "model": "LoganAI synthesis / from-scratch Transformer",
        "checkpoint": str(checkpoint),
        "validation_examples": len(rows),
        "metrics": {
            key: sum(row[key] for row in rows) / count
            for key in ("token_precision", "token_recall", "rouge_l_f1")
        },
        "nonempty_rate": sum(row["nonempty"] for row in rows) / count,
        "unsupported_number_total": sum(len(row["unsupported_numbers"]) for row in rows),
        "warning": (
            "Scores lexicales indicatifs uniquement. Ils ne mesurent pas complètement "
            "la factualité, la cohérence ni la fidélité sémantique. Relecture humaine requise."
        ),
        "examples": rows,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("model", "validation_examples", "metrics", "nonempty_rate", "unsupported_number_total", "warning")}, ensure_ascii=False, indent=2))
    print(f"Rapport détaillé : {output_path}")
    return report


def main():
    parser = argparse.ArgumentParser(description="Évaluer les résumés du modèle LoganAI.")
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--validation", type=Path, default=DEFAULT_VALIDATION)
    parser.add_argument("--output", type=Path, default=Path("reports/synthesis-evaluation.json"))
    parser.add_argument("--max-new-tokens", type=int, default=120)
    args = parser.parse_args()
    evaluate_checkpoint(args.checkpoint, args.validation, args.output, args.max_new_tokens)


if __name__ == "__main__":
    main()
