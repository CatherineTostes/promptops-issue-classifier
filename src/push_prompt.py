"""Publica o prompt local (YAML) no LangSmith Prompt Hub.

Cada execução cria um novo commit (uma nova versão) do prompt no Hub. O
commit hash devolvido é o que permite puxar EXATAMENTE aquela versão depois.

Uso:
    python -m src.push_prompt

Depois de avaliar e aprovar uma versão, promova-a para a tag de produção
(ex: "prod") na UI do LangSmith ou via SDK, para que a aplicação a consuma.
"""

from __future__ import annotations

import sys

import yaml
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langsmith import Client

from src.config import PROMPT_FILE, PROMPT_NAME


def build_prompt_from_yaml() -> ChatPromptTemplate:
    """Constrói um ChatPromptTemplate a partir do arquivo YAML versionado."""
    data = yaml.safe_load(PROMPT_FILE.read_text(encoding="utf-8"))
    messages = [(m["role"], m["content"]) for m in data["messages"]]
    return ChatPromptTemplate(messages)


def main() -> int:
    load_dotenv()
    client = Client()

    prompt = build_prompt_from_yaml()
    url = client.push_prompt(PROMPT_NAME, object=prompt)

    print(f"✅ Prompt '{PROMPT_NAME}' publicado no LangSmith.")
    print(f"   {url}")
    print()
    print("Próximo passo: avalie esta versão e, se aprovada, promova o commit")
    print(f"para a tag de produção para que a aplicação puxe '{PROMPT_NAME}:prod'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
