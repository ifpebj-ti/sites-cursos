# Catálogo de discentes

O cadastro de estudantes é mantido em uma **planilha local**, que **não é versionada**.
O que vai para o repositório é apenas o YAML gerado em `sites/<curso>/data/`.

```text
discentes/catalogo.xlsx          # privado (ignorado pelo Git)
discentes/catalogo.yaml          # alternativa em texto, também privada
discentes/modelo-catalogo.xlsx   # modelo vazio, versionado
        │
        ▼  python3 scripts/sincronizar_discentes.py
sites/ads/data/discentes.yaml                    # versionado: só autorizados
sites/ads/data/discentes_agregados.yaml          # versionado: só contagens
sites/engenharia-de-software/data/discentes.yaml
sites/engenharia-de-software/data/discentes_agregados.yaml
```

## Por que a planilha é privada

O repositório é público. A planilha de trabalho pode conter estudantes sem consentimento,
links pessoais e campos auxiliares. Mantendo-a fora do Git, esses dados não são publicados
e a única fonte versionada é o YAML que o site realmente renderiza.

## O que vai para o repositório

O gerador separa duas saídas:

| Arquivo | Conteúdo |
| --- | --- |
| `discentes.yaml` | **apenas** estudantes com consentimento aprovado e vigente, e suas honrarias |
| `discentes_agregados.yaml` | apenas contagens: em curso, egressos, turmas, anos, totais por ano e por turma |

Assim o repositório público nunca guarda o nome de quem não autorizou a publicação. Estudantes
sem termo continuam contando no panorama, mas não são identificados.

O script `scripts/verificar_privacidade.py` audita isso: falha se houver nome no YAML público
sem autorização vigente, ou se o arquivo de agregados tiver algo além de contagens. Ele roda no
`check.sh` e no deploy.

## Depois de publicar novos termos

1. `python3 scripts/processar_termos.py --publicar`
2. `python3 scripts/sincronizar_discentes.py`
3. `python3 scripts/importar_fotos.py` (se houver fotos novas)
4. `./scripts/check.sh` e commit de `sites/*/data/discentes*.yaml`

## Criar a planilha

```bash
python3 scripts/sincronizar_discentes.py --gerar-modelo
```

Abas do modelo:

- **Discentes** — uma linha por estudante;
- **Honrarias** — uma linha por premiação (opcional);
- **Instruções** — orientações e descrição de cada coluna.

Colunas de Discentes:

| Coluna | Conteúdo |
| --- | --- |
| Curso | lista suspensa: ADS ou Engenharia de Software |
| Nome | nome completo, igual ao termo assinado |
| Turma | AAAA.S, ex.: 2026.1 |
| Ano de ingresso | ex.: 2026 |
| Situação | Cursando ou Egresso |
| Ano de conclusão | somente para egressos |
| Foto | deixe em branco; o importador de fotos preenche |
| Posição da foto | Center, Top, Bottom, Left, Right ou Smart |
| LinkedIn / ORCID / Lattes | somente se o estudante autorizou links |

Colunas de Honrarias: Curso, Título, Discente, Turma, Ano, Descrição.

## Converter para YAML

```bash
python3 scripts/sincronizar_discentes.py --dry-run   # prévia, sem gravar
python3 scripts/sincronizar_discentes.py             # grava os YAMLs
```

Para usar a fonte em texto: `--fonte yaml`.
Para usar um arquivo específico: `--catalogo caminho/arquivo.xlsx`.

## Diferenciação e complementação

A conversão **não sobrescreve** o YAML. Ela compara registro por registro, usando o nome
como chave (comparação por slug, tolerando acentos e caixa):

| Situação | Comportamento |
| --- | --- |
| Estudante só na planilha | **adicionado** |
| Estudante nos dois | **atualizado** apenas nos campos preenchidos na planilha |
| Célula vazia na planilha | **preserva** o valor do YAML (foto, posição, links) |
| Estudante só no YAML | **mantido**, com aviso |
| Estudante só no YAML + `--remover-ausentes` | **removido** |

Saída típica:

```text
ads:
  + discentes: Aluno Novo
  ~ discentes: Aluno Existente — situação: 'cursando' → 'egresso'; ano de conclusão: 2026
  = discentes: Aluno Antigo (ausente da planilha; mantido do YAML)
  + honrarias: Menção nova
ads: 3 discente(s), 2 honraria(s)
```

A complementação existe para não perder trabalho já feito: o importador de fotos grava
`foto` e `foto_posicao` no YAML, e a planilha normalmente não tem esses valores.

## O que é preservado

- **Bloco `consentimento`**: lido do YAML atual de cada site. É configuração institucional
  (termo, versão, vigência, publicação de agregados) e não vem da planilha.
- **Campos extras** do YAML que não existem na planilha.

A conversão é idempotente: rodar duas vezes seguidas produz o mesmo resultado, e a segunda
execução não reporta alterações.

## Regras de privacidade

- O nome precisa ser **igual ao do termo assinado**; é por ele que o sistema localiza a
  autorização. A comparação por slug tolera acentos e caixa.
- Sem consentimento aprovado, o estudante **não aparece na relação nominal**, apenas nos
  totais agregados.
- Nunca inclua CPF, matrícula, telefone, e-mail pessoal, notas ou situação de evasão.
- Guarde a planilha em armazenamento restrito e faça backup fora do repositório.
