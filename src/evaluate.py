"""Avalia a versão atual do prompt contra o dataset e aplica o gate.

O que faz:
  1. Garante que o dataset existe no LangSmith (cria a partir do .jsonl local).
  2. Roda a classificação sobre cada exemplo via langsmith.evaluate (com tracing).
  3. Calcula accuracy e macro-F1 a partir dos resultados.
  4. Compara com os thresholds de src/config.py e sai com código != 0 se
     qualquer métrica reprovar — é assim que o CI bloqueia o Pull Request.

Uso:
    python -m src.evaluate                # avalia o commit mais recente do prompt
    python -m src.evaluate --tag staging  # avalia uma tag específica
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langsmith import Client, evaluate

from src.classifier import IssueClassification
from src.config import (
    DATASET_FILE,
    DATASET_NAME,
    LABELS,
    MODEL,
    PROMPT_NAME,
    TEMPERATURE,
    THRESHOLDS,
)


# --- Setup do dataset --------------------------------------------------------
def ensure_dataset(client: Client) -> None:
    """Cria o dataset no LangSmith a partir do .jsonl, se ainda não existir."""
    if client.has_dataset(dataset_name=DATASET_NAME):
        return

    print(f"Dataset '{DATASET_NAME}' não encontrado — criando a partir do .jsonl…")
    dataset = client.create_dataset(dataset_name=DATASET_NAME)

    inputs, outputs = [], []
    for line in DATASET_FILE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        inputs.append({"title": row["title"], "body": row["body"]})
        outputs.append({"label": row["label"]})

    client.create_examples(inputs=inputs, outputs=outputs, dataset_id=dataset.id)
    print(f"  {len(inputs)} exemplos enviados.")


# --- Alvo da avaliação -------------------------------------------------------
def make_target(client: Client, tag: str | None):
    """Cria a função alvo: puxa o prompt na versão `tag` e classifica."""
    identifier = f"{PROMPT_NAME}:{tag}" if tag else PROMPT_NAME
    prompt = client.pull_prompt(identifier)
    model = ChatOpenAI(model=MODEL, temperature=TEMPERATURE)
    chain = prompt | model.with_structured_output(IssueClassification)

    def target(inputs: dict) -> dict:
        result = chain.invoke({"title": inputs["title"], "body": inputs["body"]})
        return {"label": result.label, "confidence": result.confidence}

    return target


# --- Evaluator ---------------------------------------------------------------
def correct_label(outputs: dict, reference_outputs: dict) -> dict:
    """Score binário: 1 se a categoria prevista bate com a esperada."""
    score = int(outputs.get("label") == reference_outputs.get("label"))
    return {"key": "correct_label", "score": score}


# --- Métricas agregadas ------------------------------------------------------
def compute_metrics(pairs: list[tuple[str, str]]) -> dict:
    """Calcula accuracy e macro-F1 a partir de pares (esperado, previsto)."""
    total = len(pairs)
    correct = sum(1 for y_true, y_pred in pairs if y_true == y_pred)
    accuracy = correct / total if total else 0.0

    tp = defaultdict(int)
    fp = defaultdict(int)
    fn = defaultdict(int)
    for y_true, y_pred in pairs:
        if y_true == y_pred:
            tp[y_true] += 1
        else:
            fp[y_pred] += 1
            fn[y_true] += 1

    f1s = []
    per_class = {}
    for label in LABELS:
        precision = tp[label] / (tp[label] + fp[label]) if (tp[label] + fp[label]) else 0.0
        recall = tp[label] / (tp[label] + fn[label]) if (tp[label] + fn[label]) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
        f1s.append(f1)

    macro_f1 = sum(f1s) / len(f1s) if f1s else 0.0
    return {"accuracy": accuracy, "macro_f1": macro_f1, "per_class": per_class}


def print_report(metrics: dict) -> None:
    print("\n" + "=" * 52)
    print(" RELATÓRIO DE AVALIAÇÃO")
    print("=" * 52)
    print(f" Accuracy : {metrics['accuracy']:.3f}")
    print(f" Macro-F1 : {metrics['macro_f1']:.3f}")
    print("-" * 52)
    print(f" {'categoria':<14}{'precision':>10}{'recall':>10}{'f1':>10}")
    for label, m in metrics["per_class"].items():
        print(f" {label:<14}{m['precision']:>10.2f}{m['recall']:>10.2f}{m['f1']:>10.2f}")
    print("=" * 52)


# --- Gate --------------------------------------------------------------------
def check_thresholds(metrics: dict) -> bool:
    """Retorna True se todas as métricas atingem os mínimos configurados."""
    print("\n GATE DE QUALIDADE")
    passed = True
    for name, minimum in THRESHOLDS.items():
        value = metrics[name]
        ok = value >= minimum
        passed = passed and ok
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}: {value:.3f} (mínimo {minimum:.2f})")
    return passed


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Avalia o prompt e aplica o gate.")
    parser.add_argument("--tag", default=None, help="Tag/versão do prompt (padrão: mais recente).")
    args = parser.parse_args()

    client = Client()
    ensure_dataset(client)

    target = make_target(client, args.tag)
    results = evaluate(
        target,
        data=DATASET_NAME,
        evaluators=[correct_label],
        experiment_prefix=f"{PROMPT_NAME}-eval",
    )

    # Coleta pares (esperado, previsto) a partir do experimento.
    pairs: list[tuple[str, str]] = []
    for r in results:
        reference = r["example"].outputs or {}
        run_outputs = r["run"].outputs or {}
        y_true = reference.get("label")
        y_pred = run_outputs.get("label")
        if y_true is not None and y_pred is not None:
            pairs.append((y_true, y_pred))

    metrics = compute_metrics(pairs)
    print_report(metrics)
    passed = check_thresholds(metrics)

    if not passed:
        print("\n❌ Gate reprovado — esta versão do prompt NÃO deve ir para produção.\n")
        return 1
    print("\n✅ Gate aprovado — versão dentro dos limites de qualidade.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
