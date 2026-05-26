"""
Hodnotenie kvízu pomocou dotrénovaného LoRA adaptéra.

Skript načíta odpovede študentov zo CSV súboru, zavolá lokálny model
s LoRA adaptérom a uloží výsledky do jedného CSV súboru.
"""

import argparse
import json
import math
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"

BASE_MODEL_NAME = os.getenv("BASE_MODEL", "openai/gpt-oss-120b")
ADAPTER_PATH = Path(os.getenv("ADAPTER_PATH", str(BASE_DIR / "lora_output" / "adapter")))

_MODEL = None
_TOKENIZER = None


def create_grading_prompt(question: str, student_answer: str, max_points: float) -> str:
    """Vytvorí prompt v rovnakom štýle, aký bol použitý pri trénovaní."""
    return f"""Rola: Si vysokoškolský učiteľ predmetu objektovo-orientovaného návrhu a programovania.
Hodnotíš odpovede študentov 2. ročníka bakalárskeho štúdia.

Pravidlá hodnotenia:
- Hodnoť čo študent vie a pochopil, nie iba čo mu chýba.
- Ak je logika metódy správna, ale má iný názov, hodnoť podľa logiky.
- 0 bodov daj iba ak odpoveď je prázdna, nesúvisí so zadaním alebo neobsahuje relevantnú implementáciu.

ZADANIE (maximum {max_points:g} bodov):
{question}

ŠTUDENTSKÁ ODPOVEĎ:
{student_answer}

Výstup vráť iba ako JSON v tomto formáte:
{{
  "body": <cislo 0-{max_points:g}>,
  "feedback": "Stručné zhodnotenie v 1-2 vetách po slovensky.",
  "odovodnenie": "Krátke vysvetlenie udeleného hodnotenia po slovensky."
}}
Vráť iba JSON."""


def load_adapter_model():
    """Načíta model a LoRA adaptér"""
    global _MODEL, _TOKENIZER
    if _MODEL is not None:
        return _MODEL, _TOKENIZER

    if not ADAPTER_PATH.exists():
        print(f"Chyba: Adaptér neexistuje: {ADAPTER_PATH}")
        sys.exit(1)

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"Načítavam model: {BASE_MODEL_NAME}")
    print(f"Načítavam adaptér: {ADAPTER_PATH}")

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_NAME, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"

    model_kwargs = {
        "dtype": torch.bfloat16,
        "device_map": "auto",
        "trust_remote_code": True,
        "low_cpu_mem_usage": True,
    }

    try:
        from transformers import Mxfp4Config

        model_kwargs["quantization_config"] = Mxfp4Config(dequantize=False)
    except ImportError:
        pass

    base_model = AutoModelForCausalLM.from_pretrained(BASE_MODEL_NAME, **model_kwargs)
    model = PeftModel.from_pretrained(base_model, str(ADAPTER_PATH))
    model.eval()

    _MODEL = model
    _TOKENIZER = tokenizer
    return _MODEL, _TOKENIZER


def call_adapter_model(prompt: str) -> tuple[str, float]:
    """Zavolá lokálny model s LoRA adaptérom."""
    import torch

    start = time.time()
    model, tokenizer = load_adapter_model()

    messages = [{"role": "user", "content": prompt}]
    prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt_text, return_tensors="pt", add_special_tokens=False)

    input_device = next(model.parameters()).device
    inputs = {key: value.to(input_device) for key, value in inputs.items()}

    with torch.no_grad():
        generated = model.generate(
            **inputs,
            max_new_tokens=512,
            do_sample=False,
            temperature=None,
            top_p=None,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )

    new_tokens = generated[0, inputs["input_ids"].shape[1]:]
    text = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
    return text, time.time() - start


def parse_json_response(text: str) -> dict | None:
    """Extrahuje JSON odpoveď modelu."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    body_match = re.search(r'"body"\s*:\s*(\d+(?:\.\d+)?)', text)
    if body_match:
        return {"body": float(body_match.group(1)), "feedback": "", "odovodnenie": ""}

    return None


def extract_grade(response: str, max_points: float) -> tuple[float | None, dict | None]:
    """Vráti počet bodov a parsovaný JSON."""
    parsed = parse_json_response(response)
    if not isinstance(parsed, dict) or "body" not in parsed:
        return None, parsed

    try:
        grade = float(parsed["body"])
    except (TypeError, ValueError):
        return None, parsed

    if 0 <= grade <= max_points:
        return grade, parsed
    return None, parsed


def calculate_wasserstein_distance(values_a: list[float], values_b: list[float]) -> float:
    """Vypočíta Wassersteinovu vzdialenosť"""
    if not values_a or not values_b:
        return float("nan")

    support = sorted(set(values_a) | set(values_b))
    if len(support) == 1:
        return 0.0

    distance = 0.0
    for left, right in zip(support[:-1], support[1:]):
        cdf_a = sum(value <= left for value in values_a) / len(values_a)
        cdf_b = sum(value <= left for value in values_b) / len(values_b)
        distance += abs(cdf_a - cdf_b) * (right - left)

    return distance


def calculate_metrics(results: list[dict]) -> dict:
    """Vypočíta základné metriky medzi hodnotením učiteľa a modelu."""
    valid = [
        result for result in results
        if isinstance(result["points_given"], (int, float))
        and math.isfinite(result["points_given"])
        and math.isfinite(result["points_received"])
        and math.isfinite(result["max_points"])
        and result["max_points"] > 0
    ]

    if not valid:
        return {}

    expected = [result["points_received"] for result in valid]
    given = [result["points_given"] for result in valid]
    differences = [ai - teacher for teacher, ai in zip(expected, given)]

    norm_expected = [
        (result["points_received"] / result["max_points"]) * 5.0
        for result in valid
    ]
    norm_given = [
        (result["points_given"] / result["max_points"]) * 5.0
        for result in valid
    ]

    mae = sum(abs(diff) for diff in differences) / len(differences)
    rmse = math.sqrt(sum(diff ** 2 for diff in differences) / len(differences))

    expected_mean = sum(expected) / len(expected)
    given_mean = sum(given) / len(given)
    expected_std = math.sqrt(sum((value - expected_mean) ** 2 for value in expected) / len(expected))
    given_std = math.sqrt(sum((value - given_mean) ** 2 for value in given) / len(given))

    if len(valid) > 1 and expected_std > 0 and given_std > 0:
        covariance = sum(
            (teacher - expected_mean) * (ai - given_mean)
            for teacher, ai in zip(expected, given)
        ) / len(valid)
        correlation = covariance / (expected_std * given_std)
    else:
        correlation = None

    teacher_mean_0_5 = sum(norm_expected) / len(norm_expected)
    ai_mean_0_5 = sum(norm_given) / len(norm_given)
    teacher_std_0_5 = math.sqrt(
        sum((value - teacher_mean_0_5) ** 2 for value in norm_expected) / len(norm_expected)
    )
    ai_std_0_5 = math.sqrt(
        sum((value - ai_mean_0_5) ** 2 for value in norm_given) / len(norm_given)
    )

    return {
        "num_evaluated": len(valid),
        "parse_errors": len(results) - len(valid),
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "correlation": round(correlation, 3) if correlation is not None else None,
        "wasserstein_0_5": round(calculate_wasserstein_distance(norm_expected, norm_given), 3),
        "teacher_mean_0_5": round(teacher_mean_0_5, 3),
        "teacher_std_0_5": round(teacher_std_0_5, 3),
        "ai_mean_0_5": round(ai_mean_0_5, 3),
        "ai_std_0_5": round(ai_std_0_5, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Hodnotenie kvízu pomocou LoRA adaptéra")
    parser.add_argument("--csv", default=str(DATA_DIR / "quiz_testing.csv"), help="Cesta k testovacím dátam")
    parser.add_argument("--sample", type=int, default=None, help="Vyhodnoť len N náhodných odpovedí")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    start_time = time.time()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"Chyba: CSV súbor neexistuje: {csv_path}")
        sys.exit(1)

    print("=" * 70)
    print("HODNOTENIE KVÍZU (LoRA adaptér)")
    print(f"Bázový model: {BASE_MODEL_NAME}")
    print(f"Adaptér: {ADAPTER_PATH}")
    print("=" * 70)

    print(f"\nNačítavam dáta z: {csv_path}")
    df = pd.read_csv(csv_path, encoding="utf-8")
    print(f"Načítaných riadkov: {len(df)}")

    required_columns = [
        "Question ID",
        "Question Text",
        "Student Answer",
        "Points Received",
        "Max Points",
    ]
    missing_columns = [column for column in required_columns if column not in df.columns]
    if missing_columns:
        print(f"Chyba: V CSV chýbajú stĺpce: {', '.join(missing_columns)}")
        sys.exit(1)

    answers = df["Student Answer"].fillna("").astype(str).str.strip()
    points_received = pd.to_numeric(df["Points Received"], errors="coerce")
    max_points = pd.to_numeric(df["Max Points"], errors="coerce")

    valid_mask = (
        (answers != "")
        & (answers != "$@NULL@$")
        & (answers.str.lower() != "nan")
        & points_received.notna()
        & max_points.notna()
    )
    valid_rows = df[valid_mask].copy()
    valid_rows["Points Received"] = points_received[valid_mask]
    valid_rows["Max Points"] = max_points[valid_mask]

    if args.sample:
        valid_rows = valid_rows.sample(n=min(args.sample, len(valid_rows)), random_state=42)

    print(f"Platných odpovedí: {len(valid_rows)}")

    results = []

    for index, (_, row) in enumerate(valid_rows.iterrows(), start=1):
        expected = float(row["Points Received"])
        maximum = float(row["Max Points"])

        prompt = create_grading_prompt(
            question=row["Question Text"],
            student_answer=row["Student Answer"],
            max_points=maximum,
        )
        response, duration = call_adapter_model(prompt)
        points_given, parsed = extract_grade(response, maximum)

        if points_given is None:
            difference = None
            print(
                f"{index}/{len(valid_rows)} | Expected: {expected:g}/{maximum:g} "
                f"| Given: ERROR | Time: {duration:.1f}s",
                flush=True,
            )
        else:
            difference = points_given - expected
            print(
                f"{index}/{len(valid_rows)} | Expected: {expected:g}/{maximum:g} "
                f"| Given: {points_given:g}/{maximum:g} | Diff: {difference:g} "
                f"| Time: {duration:.1f}s",
                flush=True,
            )

        results.append({
            "Question ID": row["Question ID"],
            "Question Text": row["Question Text"],
            "Student Answer": row["Student Answer"],
            "Points Received": expected,
            "Max Points": maximum,
            "Points Given": points_given if points_given is not None else "ERROR",
            "Difference": round(difference, 3) if difference is not None else "",
            "Time": round(duration, 2),
            "Feedback": parsed.get("feedback", "") if isinstance(parsed, dict) else "",
            "Reasoning": parsed.get("odovodnenie", "") if isinstance(parsed, dict) else "",
            "points_received": expected,
            "max_points": maximum,
            "points_given": points_given,
        })

    metrics = calculate_metrics(results)
    total_duration = time.time() - start_time

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_model_name = BASE_MODEL_NAME.replace(":", "_").replace("/", "_")
    output_path = RESULTS_DIR / f"eval_lora_{safe_model_name}_{timestamp}.csv"

    csv_columns = [
        "Question ID",
        "Question Text",
        "Student Answer",
        "Points Received",
        "Max Points",
        "Points Given",
        "Difference",
        "Time",
        "Feedback",
        "Reasoning",
    ]
    csv_results = pd.DataFrame(results, columns=csv_columns)
    csv_results.to_csv(output_path, index=False, encoding="utf-8")

    print("\n" + "=" * 70)
    print("SÚHRN")
    print("=" * 70)

    if metrics:
        print(f"Vyhodnotené odpovede: {metrics['num_evaluated']}/{len(results)}")
        print(f"Chyby parsovania: {metrics['parse_errors']}")
        print(f"MAE: {metrics['mae']}")
        print(f"RMSE: {metrics['rmse']}")
        print(f"Korelácia: {metrics['correlation']}")
        print(f"Wasserstein vzdialenosť (0-5): {metrics['wasserstein_0_5']}")
        print(f"Priemer učiteľ (0-5): {metrics['teacher_mean_0_5']}")
        print(f"Smerodajná odchýlka učiteľ (0-5): {metrics['teacher_std_0_5']}")
        print(f"Priemer AI (0-5): {metrics['ai_mean_0_5']}")
        print(f"Smerodajná odchýlka AI (0-5): {metrics['ai_std_0_5']}")
    else:
        print(f"Vyhodnotené odpovede: 0/{len(results)}")
        print(f"Chyby parsovania: {len(results)}")
        print("Metriky sa nedajú vypočítať bez platných hodnotení modelu.")

    print(f"Celkový čas: {total_duration / 60:.2f} min")
    print(f"CSV uložené: {output_path}")


if __name__ == "__main__":
    main()
