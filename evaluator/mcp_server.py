"""
MCP server pre znalostnú bázu hodnotenia.

Server číta aktuálnu lokálnu znalostnú bázu v priečinku /MCP_knowledgebase
a vracia kontext pre jednu otázku.
"""

from pathlib import Path

from mcp.server.fastmcp import FastMCP


# ---------------------------- NASTAVENIA ----------------------------

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "MCP_knowledgebase"
QUESTIONS_DIR = KB_DIR / "questions"
CRITERIA_DIR = KB_DIR / "criteria"
LECTURES_DIR = KB_DIR / "lectures"

QUESTION_SECTIONS = {
    "Assignment": "zadanie",
    "Key requirements": "klucove_poziadavky",
    "Full-score conditions": "co_je_nutne_pre_plny_pocet_bodov",
    "Typical mistakes": "typicke_chyby",
    "Partial-credit guidance": "ako_hodnotit_ciastkove_riesenie",
    "Score guide": "bodove_usmernenie",
    "Calibration examples": "kalibracne_priklady",
    "Reference solution": "referencne_riesenie",
}

PATTERN_FILES = {
    "adapter": "adapter",
    "annotation": "annotation",
    "annotations": "annotation",
    "builder": "builder",
    "composite": "composite",
    "composition": "composite",
    "decorator": "decorator",
    "iterable": "iterable",
    "iterator": "iterator",
    "observer": "observer",
    "publish subscribe": "publish_subscribe",
    "publish_subscribe": "publish_subscribe",
    "visitor": "visitor",
}


# ---------------------------- POMOCNÉ FUNKCIE ----------------------------

def empty_payload(question_id: str) -> dict:
    """Vráti prázdny kontext, ak otázka alebo časť KB neexistuje."""
    return {
        "question_id": question_id,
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


def read_text(path: Path) -> str:
    """Prečíta textový súbor, alebo vráti prázdny reťazec."""
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def pattern_to_file(pattern: str) -> str:
    """Prevedie názov vzoru z otázky na názov súboru v KB."""
    key = (pattern or "").strip().lower().replace("-", " ").replace("_", " ")
    return PATTERN_FILES.get(key, key.replace(" ", "_"))


def parse_question_file(text: str, question_id: str) -> dict:
    """Rozdelí markdown otázky podľa presných nadpisov používaných v KB."""
    payload = empty_payload(question_id)
    current_key = None

    for line in text.splitlines():
        stripped = line.strip()

        if stripped.startswith("Pattern:"):
            pattern = stripped.split(":", 1)[1].strip()
            payload["vzor"] = pattern_to_file(pattern)
            continue

        if stripped.startswith("## "):
            heading = stripped[3:].strip()
            current_key = QUESTION_SECTIONS.get(heading)
            continue

        if current_key:
            payload[current_key] += line + "\n"

    for key, value in payload.items():
        if isinstance(value, str):
            payload[key] = value.strip()

    return payload


# ---------------------------- MCP SERVER ----------------------------

mcp = FastMCP("MCP Quiz Helper")


@mcp.tool()
def get_spravne_riesenie(question_id: str) -> dict:
    """Vráti otázkový kontext, kritériá a krátku teóriu z KB."""
    question_id = str(question_id).strip()
    question_text = read_text(QUESTIONS_DIR / f"{question_id}.md")
    if not question_text:
        return empty_payload(question_id)

    payload = parse_question_file(question_text, question_id)
    pattern = payload["vzor"]

    if pattern:
        payload["hodnotiace_kriteria"] = read_text(CRITERIA_DIR / f"{pattern}.md")
        payload["teoreticky_kontext"] = read_text(LECTURES_DIR / f"{pattern}.md")

    payload["spravne_riesenie"] = payload["referencne_riesenie"]
    return payload


if __name__ == "__main__":
    mcp.run(transport="stdio")
