"""
Hodnotenie študentských odpovedí pomocou Ollama a MCP znalostnej bázy.

Skript načíta odpovede zo CSV, pre každú otázku si cez MCP server načíta
kontext zo znalostnej bázy, zavolá model a uloží výsledky do jedného CSV.
"""

import asyncio
import json
import math
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


# ---------------------------- NASTAVENIA ----------------------------
#Nastavenie modelu z Ollama
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-oss:20b")
# Cesta k CSV súboru s odpoveďami študentov, defaultne je v priečinku "data"
# Ak env CSV_INPUT nie je nastavená, použije sa "data/quiz_attempts.csv"
CSV_INPUT = os.getenv("CSV_INPUT")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

#Priecinok v ktorom sa budú ukladať výsledky
RESULTS_DIR = BASE_DIR / "results"

#Cesta k skriptu MCP servera
MCP_SERVER_SCRIPT = BASE_DIR / "mcp_server.py"

OLLAMA_CONFIG = {
    "temperature": 0.3,
    "top_p": 0.95,
    "top_k": 40,
    "repeat_penalty": 1.05,
    "num_ctx": 8192,
}

_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
if not _host.startswith("http"):
    _host = f"http://{_host}"
OLLAMA_BASE_URL = _host


# ---------------------------- POMOCNÉ FUNKCIE ----------------------------

def normalize_question_id(value) -> str:
    """Upraví ID otázky tak, aby sedelo na názov markdown súboru v KB."""
    try:
        number = float(value)
        if number.is_integer():
            return str(int(number))
    except (TypeError, ValueError):
        pass
    return str(value).strip()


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


def call_ollama(prompt: str) -> tuple[str, float]:
    """Pošle prompt do Ollama API a vráti odpoveď spolu s časom spracovania."""
    start = time.time()
    full_response = ""

    try:
        requests.get(OLLAMA_BASE_URL, timeout=5)
    except requests.exceptions.ConnectionError:
        print(f"Chyba: Nedá sa pripojiť k Ollama na {OLLAMA_BASE_URL}")
        sys.exit(1)

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": True,
        "options": OLLAMA_CONFIG,
        "thinking": "high",
    }

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            stream=True,
            timeout=1200,
        )
        response.raise_for_status()

        for line in response.iter_lines():
            if line:
                data = json.loads(line.decode("utf-8"))
                full_response += data.get("response", "")

    except requests.RequestException as error:
        print(f"Chyba pri volaní Ollama: {error}")
    except json.JSONDecodeError:
        print("Chyba: Ollama vrátila neplatný JSON stream.")

    return full_response, time.time() - start


def calculate_wasserstein_distance(values_a: list[float], values_b: list[float]) -> float:
    """Vypočíta Wassersteinovu vzdialenosť pre hodnotenia."""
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


def format_section(title: str, content: str) -> str:
    """Naformátuje neprázdnu sekciu znalostnej bázy pre prompt."""
    cleaned = (content or "").strip()
    if not cleaned:
        return ""
    return f"\n## {title}\n{cleaned}\n"


def create_grading_prompt(
    question: str,
    student_answer: str,
    max_points: float,
    context: dict,
) -> tuple[str, dict]:
    """Vytvorí MCP prompt z kontextu V1 KB."""
    pattern = context.get("vzor", "")
    calibration_included = bool((context.get("kalibracne_priklady") or "").strip())
    criteria_included = bool((context.get("hodnotiace_kriteria") or "").strip())
    lecture_included = bool((context.get("teoreticky_kontext") or "").strip())
    solution = context.get("spravne_riesenie") or context.get("referencne_riesenie", "")
    solution_included = bool(solution.strip())

    context_block = "".join([
        format_section("Návrhový vzor", pattern),
        format_section("Zadanie v znalostnej báze", context.get("zadanie", "")),
        format_section("Kľúčové požiadavky", context.get("klucove_poziadavky", "")),
        format_section("Podmienky plného počtu bodov", context.get("co_je_nutne_pre_plny_pocet_bodov", "")),
        format_section("Typické chyby", context.get("typicke_chyby", "")),
        format_section("Ako hodnotiť čiastkové riešenie", context.get("ako_hodnotit_ciastkove_riesenie", "")),
        format_section("Bodové usmernenie", context.get("bodove_usmernenie", "")),
        format_section("Hodnotiace kritériá", context.get("hodnotiace_kriteria", "")),
        format_section("Krátky teoretický kontext", context.get("teoreticky_kontext", "")),
        format_section("Kalibračné príklady", context.get("kalibracne_priklady", "")) if calibration_included else "",
        format_section("Vzorové riešenie iba pre orientáciu", solution),
    ])

    prompt = f"""Rola: Si vysokoškolský učiteľ predmetu objektovo-orientovaného návrhu a programovania.
Hodnotíš odpovede študentov 2. ročníka bakalárskeho štúdia.

Kontext zo znalostnej bázy MCP:
{context_block}

Vzorové riešenie použi iba ako orientačný kontext. Neporovnávaj študentský kód riadok po riadku a uznaj aj iné správne implementácie.

ZADANIE (maximum {max_points:g} bodov):
{question}

ŠTUDENTSKÁ ODPOVEĎ:
{student_answer}

Výstup vráť iba ako JSON v tomto formáte:
{{
  "body": <cislo 0-{max_points:g}>,
  "feedback": "Stručné zhodnotenie v 2-3 vetách po slovensky.",
  "odovodnenie": "Krátke vysvetlenie udeleného hodnotenia po slovensky."
}}
Vráť iba JSON."""

    return prompt, {
        "policy": "mcp_v1_context_with_reference_solution",
        "calibration_included": calibration_included,
        "criteria_included": criteria_included,
        "lecture_included": lecture_included,
        "solution_included": solution_included,
        "context_found": bool(pattern or context_block.strip()),
    }


async def fetch_kb_context(session: ClientSession, question_id: str) -> dict:
    """Načíta kontext otázky cez MCP server."""
    empty_context = {
        "vzor": "",
        "zadanie": "",
        "klucove_poziadavky": "",
        "co_je_nutne_pre_plny_pocet_bodov": "",
        "typicke_chyby": "",
        "ako_hodnotit_ciastkove_riesenie": "",
        "bodove_usmernenie": "",
        "kalibracne_priklady": "",
        "hodnotiace_kriteria": "",
        "teoreticky_kontext": "",
        "referencne_riesenie": "",
        "spravne_riesenie": "",
    }

    try:
        result = await session.call_tool("get_spravne_riesenie", {"question_id": question_id})
        data = json.loads(result.content[0].text)
    except Exception as error:
        print(f"[MCP] Varovanie: kontext pre otázku {question_id} sa nepodarilo načítať: {error}")
        return empty_context

    for key in empty_context:
        empty_context[key] = data.get(key, "") or ""

    return empty_context


# ---------------------------- HLAVNÁ FUNKCIA ----------------------------

async def main() -> None:
    RESULTS_DIR.mkdir(exist_ok=True, parents=True)
    start_time = time.time()

    print("=" * 70)
    print(f"HODNOTENIE KVÍZU (MCP): {MODEL_NAME}")
    print(f"Ollama: {OLLAMA_BASE_URL}")
    print(f"MCP server: {MCP_SERVER_SCRIPT}")
    print("=" * 70)

    csv_path = Path(CSV_INPUT) if CSV_INPUT else DATA_DIR / "quiz_attempts.csv"
    if not csv_path.exists():
        print(f"Chyba: Súbor {csv_path} neexistuje.")
        sys.exit(1)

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

    print(f"Platných odpovedí: {len(valid_rows)}")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(MCP_SERVER_SCRIPT)],
    )
    results = []

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("MCP server pripojený\n")

            for index, (_, row) in enumerate(valid_rows.iterrows(), start=1):
                expected = float(row["Points Received"])
                maximum = float(row["Max Points"])
                question_id = normalize_question_id(row["Question ID"])

                context = await fetch_kb_context(session, question_id)
                prompt, prompt_info = create_grading_prompt(
                    question=row["Question Text"],
                    student_answer=row["Student Answer"],
                    max_points=maximum,
                    context=context,
                )

                raw_response, duration = call_ollama(prompt)
                parsed = parse_json_response(raw_response)

                points_given = None
                if parsed and "body" in parsed:
                    try:
                        points_given = float(parsed["body"])
                    except (TypeError, ValueError):
                        points_given = None

                pattern = context.get("vzor") or "-"
                if points_given is None:
                    difference = None
                    print(
                        f"{index}/{len(valid_rows)} | Vzor: {pattern} "
                        f"| Expected: {expected:g}/{maximum:g} | Given: ERROR "
                        f"| Time: {duration:.1f}s",
                        flush=True,
                    )
                else:
                    difference = points_given - expected
                    print(
                        f"{index}/{len(valid_rows)} | Vzor: {pattern} "
                        f"| Expected: {expected:g}/{maximum:g} "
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
                    "Vzor": context.get("vzor", ""),
                    "Policy": prompt_info["policy"],
                    "Calibration Included": prompt_info["calibration_included"],
                    "Criteria Included": prompt_info["criteria_included"],
                    "Lecture Included": prompt_info["lecture_included"],
                    "MCP Context Found": prompt_info["context_found"],
                    "Feedback": parsed.get("feedback", "") if parsed else "",
                    "Reasoning": parsed.get("odovodnenie", "") if parsed else "",
                    "points_received": expected,
                    "max_points": maximum,
                    "points_given": points_given,
                })

    metrics = calculate_metrics(results)
    total_duration = time.time() - start_time

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_model_name = MODEL_NAME.replace(":", "_").replace("/", "_")
    output_path = RESULTS_DIR / f"mcp_eval_{safe_model_name}_{timestamp}.csv"

    csv_columns = [
        "Question ID",
        "Question Text",
        "Student Answer",
        "Points Received",
        "Max Points",
        "Points Given",
        "Difference",
        "Time",
        "Vzor",
        "Policy",
        "Calibration Included",
        "Criteria Included",
        "Lecture Included",
        "MCP Context Found",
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
    asyncio.run(main())
