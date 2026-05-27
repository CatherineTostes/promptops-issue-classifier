"""A aplicação: puxa o prompt versionado do LangSmith e classifica issues.

O ponto central de PromptOps: a aplicação NÃO tem o texto do prompt embutido.
Ela puxa uma versão específica do Prompt Hub (por padrão a tag de produção),
então a equipe de prompt pode iterar sem tocar neste código.

Uso (CLI):
    python -m src.classifier --title "App crashes" --body "throws NPE on start"
    python -m src.classifier --title "..." --body "..." --tag staging
"""

from __future__ import annotations

import argparse
import sys
from functools import lru_cache
from typing import Literal

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langsmith import Client
from pydantic import BaseModel, Field

from src.config import MODEL, PROD_TAG, PROMPT_NAME, TEMPERATURE


class IssueClassification(BaseModel):
    """Saída estruturada da classificação."""

    label: Literal["bug", "feature", "question", "documentation"] = Field(
        description="A categoria escolhida para a issue."
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Confiança de 0 a 1 na categoria escolhida."
    )
    reasoning: str = Field(description="Justificativa curta (máx. duas frases).")


@lru_cache(maxsize=8)
def build_chain(tag: str | None = None):
    """Monta a chain (prompt versionado | modelo com saída estruturada).

    O resultado é cacheado por tag para evitar puxar o prompt a cada chamada.
    """
    client = Client()
    identifier = f"{PROMPT_NAME}:{tag}" if tag else PROMPT_NAME
    prompt = client.pull_prompt(identifier)

    model = ChatOpenAI(model=MODEL, temperature=TEMPERATURE)
    structured_model = model.with_structured_output(IssueClassification)
    return prompt | structured_model


def classify(title: str, body: str, tag: str | None = PROD_TAG) -> IssueClassification:
    """Classifica uma issue usando a versão `tag` do prompt."""
    chain = build_chain(tag)
    return chain.invoke({"title": title, "body": body})


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Classifica uma issue do GitHub.")
    parser.add_argument("--title", required=True, help="Título da issue.")
    parser.add_argument("--body", default="", help="Corpo da issue.")
    parser.add_argument(
        "--tag",
        default=PROD_TAG,
        help=f"Tag/versão do prompt a usar (padrão: {PROD_TAG}).",
    )
    args = parser.parse_args()

    result = classify(args.title, args.body, tag=args.tag)
    print(f"Categoria : {result.label}")
    print(f"Confiança : {result.confidence:.2f}")
    print(f"Motivo    : {result.reasoning}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
