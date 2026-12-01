# Catálogo de TCCs

O catálogo agora é **local**. Os documentos genéricos são compartilhados; o material de áreas de orientação de 2022 é específico de Engenharia e não é exibido em ADS.

```text
tccs/
├── catalogo.yaml                 # metadados em texto
├── catalogo.xlsx                 # metadados em planilha (opcional, tem prioridade)
└── checklist.yaml                # documentos exigidos na auditoria

themes/ifpe-curso/static/tccs/
├── acervo/                       # PDFs dos TCCs
├── documentos/                   # termos e fichas (comuns aos cursos)
├── modelos/modelo-latex.pdf
└── LICENSE

sites/engenharia-de-software/static/tccs/
├── areas-de-orientacao/2022.pdf  # documento específico de Engenharia
└── img/card-engenharia.jpg
```

## Planilha como entrada, YAML como fonte

A planilha é uma **entrada opcional e local**. Ela não é versionada: o que vai para o
repositório é o `tccs/catalogo.yaml` convertido.

```text
tccs/catalogo.xlsx    (privado, ignorado pelo Git)
        │
        ▼  python3 scripts/vincular_tccs.py --converter
tccs/catalogo.yaml    (versionado)
        │
        ▼  python3 scripts/vincular_tccs.py
sites/<curso>/data/tccs.yaml
```

Sem `--converter`, o script usa apenas o YAML e avisa quando encontra uma planilha.

A conversão não sobrescreve o que já existe:

- campos preenchidos na planilha atualizam o YAML;
- campos ausentes na planilha são preservados (por exemplo `processo`);
- TCCs que não estão na planilha são mantidos, salvo `--remover-ausentes`;
- cada execução lista o que entrou, mudou, permaneceu ou saiu.

Use `--dry-run` para ver o resultado sem gravar.

### Usando a planilha

O modelo fica em
[themes/ifpe-curso/static/tccs/modelo-catalogo.xlsx](../themes/ifpe-curso/static/tccs/modelo-catalogo.xlsx)
e também pode ser baixado pela página `/tccs/` de cada curso.

1. Baixe o modelo e abra no LibreOffice ou Excel.
2. Preencha uma linha por trabalho na aba **Catálogo**. A coluna **Curso** tem lista
   suspensa com `ADS` e `Engenharia de Software`.
3. Salve como `tccs/catalogo.xlsx`.
4. Rode:

```bash
python3 scripts/vincular_tccs.py
```

A aba **Instruções** repete essas orientações dentro da planilha.

A leitura aceita variações comuns:

- `ADS`, `Análise e Desenvolvimento de Sistemas`, `Tecnólogo` → `ads`;
- `Engenharia`, `Engenharia de Software` → `engenharia-de-software`;
- semestre `2026.2`, `2026/2`, `2026-2` ou célula numérica → `2026.2`;
- ano vazio preenchido a partir do semestre;
- palavras-chave separadas por `;`;
- DOI com ou sem `https://doi.org/`;
- **dupla ou grupo**: separe os autores por `;` na coluna Autor
  (ex.: `Ana Silva; Bruno Souza`). Cada autor é vinculado ao seu perfil, quando houver
  consentimento aprovado.

Regenerar o modelo:

```bash
python3 scripts/vincular_tccs.py --gerar-modelo
```

## Adicionar um TCC pela planilha

```bash
python3 scripts/vincular_tccs.py --gerar-modelo
python3 scripts/vincular_tccs.py --converter
```

## Adicionar um TCC direto no YAML

1. Salve o PDF em:

```text
themes/ifpe-curso/static/tccs/acervo/<semestre>/<slug>/tcc.pdf
```

2. Acrescente a entrada em `tccs/catalogo.yaml`:

```yaml
tccs:
  - curso: "engenharia-de-software"   # ou "ads"
    titulo: "Título"
    autor: "Nome do discente"
    orientador: "Nome do docente"
    coorientador: ""
    ano: 2026
    semestre: "2026.2"
    resumo: "Resumo"
    palavras_chave: ["TCC", "Engenharia de Software"]
    pdf: "acervo/2026.2/slug/tcc.pdf"
    doi: ""
```

3. Rode:

```bash
python3 scripts/vincular_tccs.py
./scripts/build.sh
```

## Vínculo automático

O script `vincular_tccs.py`:

- filtra os TCCs por `curso`;
- procura o autor em `discentes.yaml`;
- só cria o link para o perfil do egresso se houver consentimento aprovado;
- procura orientador e coorientador no cadastro central;
- gera `sites/ads/data/tccs.yaml` e `sites/engenharia-de-software/data/tccs.yaml`.

O workflow **Atualizar catálogo de TCCs** executa esse processo quando `tccs/**` ou os
arquivos estáticos de TCC mudam, e também pode ser disparado manualmente.

## Observações

- O PDF deve ser a versão aprovada pela banca.
- O depósito deve seguir o Regulamento de TCC do IFPE e o termo de depósito.
- O autor só é vinculado ao perfil de discente se estiver cadastrado como egresso e tiver
  consentimento aprovado.
- Os documentos originais importados do antigo repositório estão preservados em
  `docs/tccs/repositorio-original.md` e `docs/tccs/LICENSE`.


## Auditoria do fluxo

O script `scripts/avaliar_tccs.py` verifica:

- campos obrigatórios e duplicidades do catálogo;
- existência e legibilidade do PDF final;
- número de páginas, camada de texto e seções esperadas
  (Resumo, Abstract, Introdução, Conclusão/Considerações finais e Referências);
- presença do título, autor e orientador no PDF;
- vínculo do autor com discentes e consentimento;
- vínculo do orientador com o corpo docente;
- documentos assinados do processo.

Auditoria completa, incluindo termos privados:

```bash
python3 scripts/avaliar_tccs.py
```

Auditoria pública, sem termos (usada no CI):

```bash
python3 scripts/avaliar_tccs.py --sem-termos --strict
```

Relatórios:

```bash
python3 scripts/avaliar_tccs.py --markdown tccs/relatorios/tccs.md --json tccs/relatorios/tccs.json
```

### Processo privado

Os documentos assinados ficam em:

```text
tccs/processos/<curso>/<semestre>/<slug>/
├── termo-deposito.pdf
├── termo-compromisso.pdf
├── termo-responsabilidade.pdf
├── ficha-avaliacao.pdf
└── ata-defesa.pdf
```

Essa pasta é ignorada pelo Git. O relatório não imprime o conteúdo dos termos;
apenas informa se cada documento foi localizado.

O checklist pode ser ajustado em `tccs/checklist.yaml`.
