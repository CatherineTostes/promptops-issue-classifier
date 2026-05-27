# 🏷️ PromptOps — Classificador de Issues do GitHub

Um classificador de issues que trata o **prompt como um artefato versionado e
testável**, não como uma string perdida no código. As mudanças de prompt passam
por um **gate de qualidade automático** no CI: se as métricas caírem, o Pull
Request é bloqueado — exatamente como um teste de regressão para código.

Construído com **[LangSmith](https://smith.langchain.com)** (Prompt Hub +
avaliação + tracing), **LangChain** e a **API da OpenAI**.

> Projeto de prática do módulo *Gerenciamento e Versionamento de Prompts* do
> MBA em Engenharia de Software com IA (Full Cycle).

---

## A ideia em uma frase

> O texto do prompt **não vive no código**. Ele vive no LangSmith Prompt Hub,
> versionado. A aplicação puxa uma versão específica (`prod`). Toda alteração é
> avaliada contra um dataset antes de poder virar produção.

```
   Editar prompt          Abrir Pull Request          CI (GitHub Actions)
  prompts/*.yaml   ──▶   git push / PR        ──▶   ┌───────────────────────┐
                                                    │ 1. pytest (estrutura) │
                                                    │ 2. push p/ LangSmith  │
                                                    │ 3. avaliar + gate     │
                                                    └──────────┬────────────┘
                                                               │
                                          métricas OK? ────────┤
                                            ✅ merge  ◀─ sim    │
                                            ❌ bloqueia ◀─ não  │
                                                               ▼
   Aplicação  ──▶  pull_prompt("github-issue-classifier:prod")  ──▶  classifica
```

A separação de responsabilidades é o ponto: quem ajusta prompt mexe só no
`prompts/`, sem tocar na lógica da aplicação; e a aplicação troca de versão sem
ninguém reescrever prompt no meio do código.

---

## Estrutura

```
promptops-issue-classifier/
├── prompts/
│   └── issue_classifier.yaml      # fonte da verdade do prompt (versionada no Git)
├── datasets/
│   └── issues.jsonl               # 20 issues rotuladas para avaliação
├── src/
│   ├── config.py                  # nomes, modelo, labels, thresholds do gate
│   ├── push_prompt.py             # publica o prompt no LangSmith (novo commit)
│   ├── classifier.py              # a aplicação: puxa a versão e classifica
│   └── evaluate.py                # roda avaliação + aplica o gate de qualidade
├── tests/
│   └── test_prompt.py             # testes pytest da estrutura do prompt
├── .github/workflows/
│   └── eval.yml                   # CI: gate de qualidade em cada PR
├── requirements.txt
└── .env.example
```

---

## Categorias

O classificador rotula cada issue em uma de quatro categorias: `bug`,
`feature`, `question` e `documentation`. As regras de desempate (ex: "relata
erro e pede correção → bug") ficam explícitas no próprio prompt.

---

## Como rodar

### 1. Pré-requisitos

- Python 3.11+
- Conta no [LangSmith](https://smith.langchain.com) (free tier serve)
- Chave da [API da OpenAI](https://platform.openai.com/api-keys)

### 2. Setup

```bash
git clone <seu-fork>
cd promptops-issue-classifier

python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # e preencha as chaves
```

### 3. Publique a primeira versão do prompt

```bash
python -m src.push_prompt
```

Isso cria o prompt no Prompt Hub e devolve a URL do commit. Na primeira vez,
promova esse commit para a tag `prod` (pela UI do LangSmith) para a aplicação
poder consumi-lo.

### 4. Classifique uma issue

```bash
python -m src.classifier \
  --title "App crashes on startup after the latest update" \
  --body "It throws a NullPointerException right when it opens."
# Categoria : bug
# Confiança : 0.97
# Motivo    : Relata uma exceção em algo que deveria funcionar.
```

### 5. Avalie e veja o gate em ação

```bash
python -m src.evaluate
```

Saída (exemplo):

```
==================================================
 RELATÓRIO DE AVALIAÇÃO
==================================================
 Accuracy : 0.950
 Macro-F1 : 0.948
--------------------------------------------------
 categoria      precision    recall        f1
 bug                 1.00      1.00      1.00
 feature             0.83      1.00      0.91
 ...
==================================================

 GATE DE QUALIDADE
  [PASS] accuracy: 0.950 (mínimo 0.85)
  [PASS] macro_f1: 0.948 (mínimo 0.85)

✅ Gate aprovado — versão dentro dos limites de qualidade.
```

---

## O ciclo de versionamento (o que o módulo ensina, na prática)

1. **Edite** `prompts/issue_classifier.yaml` e abra um Pull Request.
2. O **CI** roda automaticamente: testes de estrutura → publica a versão no
   LangSmith → avalia contra o dataset → aplica o gate.
3. Se **qualquer métrica** ficar abaixo do threshold em `src/config.py`, o
   check falha e o **PR fica bloqueado**.
4. Aprovado e mergeado, você **promove** o commit para a tag `prod` — e a
   aplicação passa a puxar a nova versão **sem nenhuma mudança de código**.

Use o **tracing do LangSmith** para investigar cada classificação errada: ele
mostra o input exato, o prompt renderizado e a saída do modelo.

---

## Configurando o CI

No seu repositório, adicione dois *secrets* (Settings → Secrets and variables →
Actions):

- `OPENAI_API_KEY`
- `LANGSMITH_API_KEY`

O workflow `.github/workflows/eval.yml` dispara em PRs que tocam `prompts/`,
`datasets/`, `src/` ou `tests/`.

---

## Ideias de evolução

- **A/B entre versões**: avaliar `prod` vs a versão do PR e comentar a
  diferença de métricas direto no Pull Request.
- **Mais evaluators**: além do acerto de categoria, medir calibração da
  confiança ou usar um LLM-as-judge para a qualidade da justificativa.
- **Dataset maior e real**: importar issues reais de um repo público via API do
  GitHub e rotular para ampliar a cobertura.

---

## Stack

LangSmith · LangChain · OpenAI (GPT-4.1 Mini) · Pydantic · pytest · GitHub Actions
