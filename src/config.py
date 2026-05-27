"""Configuração central do projeto.

Tudo que é compartilhado entre os scripts vive aqui: nomes de recursos no
LangSmith, modelo, categorias válidas e os thresholds que o gate de CI usa
para aprovar (ou reprovar) uma mudança de prompt.
"""

from __future__ import annotations

import os
from pathlib import Path

# --- Caminhos ----------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
PROMPT_FILE = ROOT_DIR / "prompts" / "issue_classifier.yaml"
DATASET_FILE = ROOT_DIR / "datasets" / "issues.jsonl"

# --- Recursos no LangSmith ---------------------------------------------------
# Nome do prompt no Prompt Hub. A aplicação puxa por "<NOME>:<tag>".
PROMPT_NAME = os.getenv("PROMPT_NAME", "github-issue-classifier")

# Tag que a "produção" consome. Você promove um commit para esta tag quando
# ele passa na avaliação (pela UI do LangSmith ou via SDK).
PROD_TAG = os.getenv("PROMPT_PROD_TAG", "prod")

# Dataset de avaliação no LangSmith (criado a partir do .jsonl local).
DATASET_NAME = os.getenv("DATASET_NAME", "github-issues-eval")

# --- Modelo ------------------------------------------------------------------
# gpt-4.1-mini: bom equilíbrio custo/qualidade. Alternativas mais baratas para
# classificação: "gpt-4.1-nano" (mais econômico) ou um GPT-5.4 nano/mini.
MODEL = os.getenv("MODEL", "gpt-4.1-mini")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))

# --- Categorias --------------------------------------------------------------
LABELS = ["bug", "feature", "question", "documentation"]

# --- Thresholds do gate de qualidade ----------------------------------------
# Se QUALQUER métrica abaixo ficar abaixo do mínimo, evaluate.py sai com
# código != 0 e o CI reprova o Pull Request.
THRESHOLDS = {
    "accuracy": 0.85,
    "macro_f1": 0.85,
}
