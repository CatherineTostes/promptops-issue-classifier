"""Testes de estrutura do prompt (rodam sem chamar nenhuma API).

São testes baratos e determinísticos que pegam erros óbvios ANTES de gastar
tokens na avaliação: prompt vazio, persona ausente, esquecimento de [TODO],
variáveis de template faltando, etc. Rodam primeiro no CI.
"""

from __future__ import annotations

import yaml

from src.config import LABELS, PROMPT_FILE


def load_prompt() -> dict:
    return yaml.safe_load(PROMPT_FILE.read_text(encoding="utf-8"))


def get_message(prompt: dict, role: str) -> str:
    for m in prompt["messages"]:
        if m["role"] == role:
            return m["content"]
    return ""


def test_prompt_file_loads():
    """O YAML do prompt deve carregar e ser um dicionário."""
    prompt = load_prompt()
    assert isinstance(prompt, dict)


def test_has_non_empty_system_message():
    """Deve existir uma system message não vazia."""
    system = get_message(load_prompt(), "system")
    assert system.strip(), "A system message está vazia."


def test_defines_a_persona():
    """O prompt deve definir uma persona/papel (boa prática)."""
    system = get_message(load_prompt(), "system").lower()
    assert "você é" in system, "O prompt não define uma persona ('Você é...')."


def test_mentions_all_labels():
    """Todas as categorias válidas precisam ser citadas no prompt."""
    system = get_message(load_prompt(), "system").lower()
    missing = [label for label in LABELS if label not in system]
    assert not missing, f"Categorias ausentes no prompt: {missing}"


def test_user_message_has_template_variables():
    """A user message deve conter as variáveis {title} e {body}."""
    user = get_message(load_prompt(), "user")
    assert "{title}" in user, "Falta a variável {title}."
    assert "{body}" in user, "Falta a variável {body}."


def test_no_leftover_todos():
    """Não pode sobrar marcador [TODO] no prompt."""
    full_text = " ".join(m["content"] for m in load_prompt()["messages"]).lower()
    assert "[todo]" not in full_text and "todo:" not in full_text, "Há um [TODO] pendente."


def test_labels_match_config():
    """A lista de labels do YAML deve bater com a de config.py."""
    prompt = load_prompt()
    assert sorted(prompt["labels"]) == sorted(LABELS), "labels do YAML divergem do config."
