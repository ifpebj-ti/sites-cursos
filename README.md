# Portais dos cursos de Tecnologia — IFPE Campus Belo Jardim

Dois portais de curso + um portal de entrada, construídos com **Hugo** e publicados no **GitHub Pages**:

- **Análise e Desenvolvimento de Sistemas (ADS)** — Curso Superior de Tecnologia, matriz 2027.1.
- **Engenharia de Software (BES)** — Bacharelado, matriz 2026.1.
- **Portal de entrada** — página inicial que apresenta e conecta os dois cursos.

O conteúdo acadêmico fica em arquivos **Markdown** e **YAML**; a matriz curricular interativa, os gráficos e o catálogo de optativas são gerados a partir de uma única fonte de dados (`data/matriz.yaml`). Assim, atualizar o curso não exige editar HTML ou JavaScript.

## Prévia

![Portal de entrada dos cursos](docs/preview/portal.png)

![Matriz curricular interativa de ADS](docs/preview/matriz-ads.png)


## Site publicado

Com o repositório `ifpebj-ti/sites-cursos`:

- Portal: `https://ifpebj-ti.github.io/sites-cursos/`
- ADS: `https://ifpebj-ti.github.io/sites-cursos/ads/`
- Engenharia de Software: `https://ifpebj-ti.github.io/sites-cursos/engenharia-de-software/`

Se o repositório tiver outro nome ou for uma conta de usuário/organização diferente, ajuste o `baseURL` nos três arquivos `hugo.toml` (veja [Publicação](#publicação-no-github-pages)).

## O que já está pronto

- Portal de entrada com cartões dos dois cursos.
- Home institucional de cada curso, com indicadores, destaques, atalhos, formas de ingresso e contato.
- **Matriz curricular interativa** com:
  - visão por áreas × períodos e visão compacta;
  - busca, filtros por área e contagem de componentes;
  - seleção de componente com ementa, pré-requisitos diretos/indiretos e disciplinas desbloqueadas;
  - desenho das conexões em SVG, com destaque da cadeia;
  - simulação de optativas nos slots da matriz;
  - gráfico de carga horária por área e quadro de integralização;
  - link compartilhável (`?d=CÓDIGO`) e atalhos de teclado (`Esc`, `/`).
- Páginas de perfil profissional, informações básicas, docentes, documentos, legislação, gestão/estrutura e editais.
- **Cadastro central de docentes** em `dados/docentes.yaml`, com o campo `cursos` para indicar em quais cursos cada docente atua.
- **Página individual por docente** em `/docentes/<slug>/`, gerada automaticamente a partir do cadastro central, com foto, dados funcionais, links acadêmicos e resumo.
- **Resumos acadêmicos automáticos** montados a partir do ORCID e do Lattes, atualizados mensalmente por um workflow próprio.
- **Página de Horários** por curso, com o horário semanal de cada período/turma e a distribuição de disciplinas por docente.
- **Horário individual nos perfis docentes**, com disciplinas, dias, horários e carga horária do semestre.
- **Página de Discentes** com turmas em andamento por ano de ingresso, egressos, honrarias e links opcionais de LinkedIn, ORCID e Lattes.
- **Equipe técnico-administrativa (TAEs)** na página de gestão, com setor, atribuições, foto e canais de atendimento.
- **Página de TCCs** para ADS e Engenharia, com catálogo local, PDFs, autores, orientadores, documentos e instruções de depósito.
- **Retorno ao portal dos cursos** no cabeçalho, na trilha de navegação e no rodapé de todas as páginas dos cursos.
- Página **Componentes curriculares** com tabela completa por período e ementário em `<details>` (funciona sem JavaScript e é adequada para impressão).
- Identidade visual institucional: logotipo oficial do IFPE no cabeçalho e no rodapé, favicon derivado do símbolo e imagens Open Graph com a marca.
- Páginas 404, `robots.txt`, `sitemap.xml`, Open Graph, dados estruturados (Schema.org `Course`) e favicon.
- Acessibilidade: link de pular conteúdo, foco visível, navegação por teclado, `aria-live` no inspetor, contraste, respeito a `prefers-reduced-motion`.
- Deploy automatizado com GitHub Actions.

## Estrutura do repositório

```text
.
├── .github/workflows/
│   ├── deploy.yml                   # build dos três sites e publicação no Pages
│   ├── atualizar-resumos.yml        # atualização mensal dos resumos (ORCID/Lattes)
│   ├── importar-planilhas.yml       # importa horários e distribuição docente
│   ├── importar-fotos.yml           # copia fotos e atualiza vínculos
│   ├── atualizar-tccs.yml           # gera os catálogos locais de TCCs
│   ├── validar-tccs.yml             # audita catálogo, PDFs e fluxo público
│   └── sincronizar-docentes.yml     # distribui o cadastro central entre os cursos
├── dados/
│   ├── docentes.yaml                # fonte única do corpo docente
│   └── taes.yaml                    # fonte única dos TAEs
├── docentes/                        # privado: planilha de trabalho (ignorada pelo Git)
│   └── modelo-catalogo.xlsx         # modelo vazio, versionado
├── discentes/                       # privado: planilha de trabalho (ignorada pelo Git)
│   ├── catalogo.xlsx                # catálogo de discentes (não versionado)
│   ├── catalogo.yaml                # alternativa em texto (não versionada)
│   └── modelo-catalogo.xlsx         # modelo vazio, versionado
├── tccs/
│   ├── catalogo.yaml                # catálogo de TCCs (versionado)
│   ├── catalogo.xlsx                # planilha de trabalho (não versionada)
│   ├── checklist.yaml               # documentos exigidos na auditoria
│   └── processos/                   # privado: termos, ficha e ata (ignorado)
├── fotos/
│   ├── docentes/                    # originais dos docentes
│   └── discentes/<curso>/           # originais dos discentes
├── termos/                          # privado: termos assinados e planilha (não versionado)
│   ├── ads/
│   ├── engenharia-de-software/
│   └── modelo/
├── planilhas/
│   └── 2026.2/                      # planilhas originais, versionadas por semestre
├── scripts/
│   ├── build.sh                     # gera public/ no mesmo formato do CI
│   ├── dev.sh                       # pré-visualização local
│   ├── build_ifpe.sh                # pacote estático para o site do IFPE
│   ├── gerar_wxr.py                 # gera arquivo WXR para importar no WordPress
│   ├── check.sh                     # build + verificação de links
│   ├── check_links.py
│   ├── atualizar_resumos.py         # coleta ORCID/Lattes e grava data/resumos.yaml
│   ├── importar_planilhas.py        # lê horários/cargas e grava os YAMLs
│   ├── importar_fotos.py            # copia fotos e atualiza os links nos YAMLs
│   ├── processar_termos.py          # extrai termos, gera planilha e publica consentimentos
│   ├── sincronizar_discentes.py     # gera o cadastro de discentes por curso
│   ├── docentes_catalogo.py         # leitura/escrita do catálogo de docentes
│   ├── discentes_catalogo.py        # leitura/escrita do catálogo de discentes
│   ├── vincular_tccs.py             # importa TCCs e vincula autores/orientadores
│   ├── avaliar_tccs.py              # audita a completude do fluxo de TCCs
│   ├── catalogo_comum.py            # utilitários de planilha compartilhados
│   ├── sincronizar_docentes.py      # distribui o cadastro central entre os cursos
│   ├── sincronizar_taes.py          # distribui os TAEs entre os cursos
│   └── requirements.txt
├── sites/
│   ├── portal/                      # portal de entrada
│   ├── ads/                         # site de ADS
│   └── engenharia-de-software/      # site de Engenharia de Software
└── themes/ifpe-curso/               # tema compartilhado (CSS, JS, layouts, imagens e acervo TCC)
```

Cada site tem a mesma organização interna:

```text
sites/ads/
├── hugo.toml
├── content/                         # páginas em Markdown
│   ├── docentes/
│   │   ├── _index.md                # listagem do corpo docente
│   │   └── _content.gotmpl          # gera uma página por docente
│   ├── discentes.md                 # turmas, egressos e honrarias
│   ├── tccs.md                      # catálogo de TCCs
│   ├── termo-de-consentimento-discentes.md  # termo exigido para publicar discentes
│   └── horarios.md                  # página de horários e distribuição
├── data/                            # dados editáveis em YAML
│   ├── curso.yaml                   # nome, resolução, KPIs, navegação, links
│   ├── matriz.yaml                  # matriz curricular (fonte única)
│   ├── docentes.yaml                # gerado a partir de dados/docentes.yaml
│   ├── taes.yaml                    # gerado a partir de dados/taes.yaml
│   ├── discentes.yaml               # gerado: apenas estudantes autorizados
│   ├── discentes_agregados.yaml     # gerado: apenas contagens
│   ├── consentimentos.yaml          # autorizações aprovadas (gerado)
│   ├── tccs.yaml                    # catálogo de TCCs (gerado)
│   ├── resumos.yaml                 # resumos automáticos (gerado pelo script)
│   ├── horarios.yaml                # horário semanal por período (gerado)
│   ├── distribuicao.yaml            # disciplinas e carga por docente (gerado)
│   ├── planejamento.yaml            # distribuição planejada da turma 2027.1 de ADS (gerado)
│   ├── documentos.yaml
│   ├── legislacao.yaml
│   ├── infraestrutura.yaml
│   ├── perfil.yaml
│   ├── carga_horaria.yaml
│   ├── acessos.yaml
│   └── gestao.yaml
└── static/
    ├── documentos/                  # PDFs disponíveis para download
    └── img/                         # Open Graph, logo, img/docentes/ e img/discentes/
```

## Pacote para o site do IFPE (WordPress)

Além do GitHub Pages, os três sites podem ser compilados como um pacote estático para
incorporar no site institucional:

```bash
./scripts/build_ifpe.sh                                                      # portátil
BASE_URL=https://portal.ifpe.edu.br/belojardim/cursos/ ./scripts/build_ifpe.sh  # endereço fixo
```

Gera `dist/ifpe/` e `dist/ifpe-portais.zip`. O pacote funciona em subdiretório, sem PHP
nem banco de dados, e preserva a matriz interativa e os demais componentes.

Para importar o conteúdo como páginas do WordPress:

```bash
python3 scripts/gerar_wxr.py --base-url https://portal.ifpe.edu.br/belojardim/cursos/
```

Gera `dist/portais-cursos.wxr` (79 páginas, hierarquia preservada, CSS e JS embutidos).
O fluxo foi testado em WordPress 6.7.2 local: 79/79 páginas, anexos baixados e matriz
interativa funcionando.

Instruções de integração, tamanho e limitações em
[docs/ifpe-wordpress/README.md](docs/ifpe-wordpress/README.md).

## Pré-visualização local

Requisitos: **Hugo Extended 0.154.5** (ou superior) e Python 3 com as dependências dos scripts.

```bash
pip install -r scripts/requirements.txt
```

```bash
# ADS
./scripts/dev.sh ads

# Engenharia de Software
./scripts/dev.sh engenharia-de-software

# Portal
./scripts/dev.sh portal
```

O site fica em `http://localhost:1313/`. Também é possível usar diretamente:

```bash
hugo server --source sites/ads --baseURL http://localhost:1313/
```

Para gerar os três sites em `public/`, exatamente como no deploy:

```bash
./scripts/build.sh
./scripts/check.sh
```

Para abrir o build de produção com os caminhos corretos (`/sites-cursos/...`):

```bash
mkdir -p .serve
ln -sfn ../public .serve/sites-cursos
python3 -m http.server 8080 --directory .serve
# abra http://localhost:8080/sites-cursos/
```

## Atualizar a matriz curricular

A matriz é definida em `sites/<curso>/data/matriz.yaml`. O arquivo tem três blocos:

```yaml
meta:
  semestres: 6
  semestre_rotulo: Período
  curso: Tecnologia em Análise e Desenvolvimento de Sistemas
  resolucao: Resolução CONSUP/IFPE nº 379, de 18 de novembro de 2026
  matriz: "2027.1"

areas:
  - id: prog
    nome: Programação e Desenvolvimento
    curto: Programação
    cor: "#0043ce"
    fundo: "#edf5ff"
    descricao: ...

courses:
  - code: FPRG_01
    name: Fundamentos de Programação
    semester: 1
    area: prog
    credits: 4.5
    ha: 90
    hr: 67.5
    prereqs: []
    ementa: ...

electives:
  - code: APMQ_OP
    name: Aprendizagem de Máquina
    area: ia
    credits: 3
    ha: 60
    hr: 45
    prereqs: [ICOM_05]
    ementa: ...
```

Regras importantes:

- `code` é o identificador usado nas conexões de pré-requisito; não repita códigos.
- `semester` é o número do período (1 a 6 em ADS; 1 a 8 em Engenharia).
- `area` deve existir em `areas`; as cores são aplicadas automaticamente aos cartões, filtros e gráficos.
- `prereqs` lista **códigos** de componentes do mesmo curso. A cadeia direta/indireta e o desenho das setas são calculados sozinhos.
- `ha` = horas-aula; `hr` = horas-relógio; `credits` pode ser decimal (ex.: `4.5`).
- Para criar um **slot de optativa**, use `slot: true` (sem `prereqs`), como em `OPT1_06`. O JS vincula a optativa escolhida ao slot e recalcula a cadeia.
- Para adicionar uma área, inclua um item em `areas` com `id`, `nome`, `curto`, `cor` e `fundo`. Nada mais precisa ser alterado.
- A soma de carga horária por período, o quadro de áreas e o total de componentes são recalculados automaticamente.

Depois de editar, rode `./scripts/check.sh` e confira a matriz no navegador.

## Atualizar os demais dados

| Arquivo | Conteúdo |
| :--- | :--- |
| `data/curso.yaml` | Nome do curso, titulação, modalidade, turno, carga horária, vagas, resolução, processo, coordenador, KPIs, destaques e itens da navegação. |
| `data/docentes.yaml` | **Gerado** a partir de [dados/docentes.yaml](dados/docentes.yaml); não editar. O cadastro central contém `cursos` e `coordenacao` por docente. |
| `data/discentes.yaml` | Turmas, egressos, honrarias, links e configuração do consentimento. Os dados só são renderizados se o termo existir e estiver vigente. |
| `data/consentimentos.yaml` | **Gerado** por `processar_termos.py`; contém apenas autorizações aprovadas, com versão, data e permissões de foto/links. |
| `data/tccs.yaml` | **Gerado** por `vincular_tccs.py` a partir de `tccs/catalogo.yaml`. |
| `dados/docentes.yaml` | Fonte central **versionada**. Pode ser gerada a partir de `docentes/catalogo.xlsx` com `--converter`. |
| `data/discentes.yaml` | **Gerado** por `sincronizar_discentes.py`; contém apenas estudantes com consentimento aprovado. |
| `data/discentes_agregados.yaml` | **Gerado**; apenas contagens (sem nomes) usadas no panorama da página de discentes. |
| `data/resumos.yaml` | Resumos acadêmicos gerados automaticamente a partir de ORCID e Lattes. **Não é necessário editar manualmente**: o workflow mensal atualiza o arquivo. |
| `data/horarios.yaml` | Horário semanal por período e turma, gerado a partir da planilha do semestre. **Não editar manualmente**. |
| `data/distribuicao.yaml` | Disciplinas, dias e carga horária por docente no semestre, gerados a partir das planilhas. **Não editar manualmente**. |
| `data/planejamento.yaml` | Distribuição planejada da primeira turma de ADS (2027.1), gerada a partir das abas `ADS-T*`. **Não editar manualmente**. |
| `data/documentos.yaml` | Título, descrição, ato normativo e `arquivo` (caminho dentro de `static/`, ex.: `documentos/arquivo.pdf`). Sem `arquivo`, o cartão aparece como “Em atualização”. |
| `data/legislacao.yaml` | Grupos de normas e links externos. |
| `data/infraestrutura.yaml` | Salas, laboratórios, biblioteca e acessibilidade. |
| `data/perfil.yaml` | Competências do egresso e campos de atuação. |
| `data/carga_horaria.yaml` | Quadro de integralização exibido nas informações básicas e na matriz. |
| `data/acessos.yaml` | Formas de ingresso. |
| `data/gestao.yaml` | Coordenação, NDE, colegiado e contato. |

### Fotos e links acadêmicos dos docentes

A página de docentes exibe os professores em cartões com altura uniforme. O cadastro central aceita
campos opcionais de links acadêmicos e foto:

```yaml
  - nome: "Guilherme José de Carvalho Cavalcanti"
    cursos:
      - ads
      - engenharia-de-software
    titulacao: "Doutorado"
    regime: "Dedicação Exclusiva"
    tempo: 7
    areas: "Desenvolvimento colaborativo de software"
    orcid: "0000-0002-1825-0097"                    # ID ou URL completa
    lattes: "http://lattes.cnpq.br/1234567890123456" # ID ou URL completa
    foto: "img/docentes/guilherme-cavalcanti.jpg"    # preenchido automaticamente
    foto_posicao: "Center"                           # opcional
```

- **`orcid`** e **`lattes`** aceitam ID/handle ou URL; o template normaliza.
- **`foto`** é preenchido pelo importador a partir do arquivo original em `fotos/docentes/`.
- **`foto_posicao`** define o ponto focal do recorte (`Center`, `Top`, `Bottom`, `Left`, `Right`, `Smart`).
- O build recorta em quadrado e gera WebP: **256×256** para o cartão e **448×448** para o perfil.
- Sem foto, aparecem as iniciais; se a imagem falhar, o JavaScript revela as iniciais.
- Fotos de pessoas devem ser publicadas com autorização e conforme a LGPD.

#### Enviar a foto de um docente

1. Coloque o original em:

```text
fotos/docentes/<slug-do-docente>.jpg
```

2. Rode:

```bash
python3 scripts/importar_fotos.py
```

O script copia para `themes/ifpe-curso/assets/img/docentes/`, atualiza `foto` no cadastro central
e regenera os cadastros dos cursos. O build seguinte faz recorte, WebP e redimensionamento.

### Fotos dos discentes

1. Coloque o original em:

```text
fotos/discentes/ads/<slug-do-discente>.jpg
fotos/discentes/engenharia-de-software/<slug-do-discente>.jpg
```

2. Rode:

```bash
python3 scripts/importar_fotos.py
```

O script copia para `sites/<curso>/assets/img/discentes/` e atualiza `foto` no YAML do curso.
O cartão gera automaticamente **192×192** WebP; sem foto, aparecem as iniciais.

- Extensões aceitas: JPG, JPEG, PNG e WebP.
- Use o slug que aparece na URL do perfil.
- `foto_posicao` também vale para discentes.
- O `./scripts/build.sh` e o `./scripts/dev.sh` executam o importador automaticamente.
- O workflow [importar-fotos.yml](.github/workflows/importar-fotos.yml) faz o mesmo quando
  arquivos são enviados para `fotos/**`.
- Instruções resumidas: [fotos/README.md](fotos/README.md).

> Também é possível apontar `foto` diretamente para um arquivo em `assets/` ou `static/`.
> Arquivos em `static/` funcionam como fallback, mas não passam pelo recorte automático.

### Cadastro central de docentes

O corpo docente é mantido em um único arquivo: [dados/docentes.yaml](dados/docentes.yaml).
Cada registro informa em quais cursos o docente atua e, quando houver, em quais cursos exerce
coordenação:

```yaml
docentes:
  - nome: "Nome do Docente"
    cursos:
      - ads
      - engenharia-de-software
    coordenacao:
      - ads
    titulacao: "Doutorado"
    regime: "Dedicação Exclusiva"
    tempo: 10
    areas: "Área 1, Área 2"
    orcid: "0000-0000-0000-0000"
    lattes: "1234567890123456"
```

Valores válidos em `cursos`/`coordenacao`: `ads` e `engenharia-de-software`.

Depois de editar, rode:

```bash
python3 scripts/sincronizar_docentes.py
```

O comando gera apenas os docentes de cada curso em `sites/*/data/docentes.yaml`. O
`./scripts/build.sh` e o `./scripts/dev.sh` executam essa sincronização automaticamente.
O workflow [sincronizar-docentes.yml](.github/workflows/sincronizar-docentes.yml) faz o mesmo
quando `dados/docentes.yaml` é alterado no repositório.

> Não edite `sites/*/data/docentes.yaml`: são arquivos gerados. A fonte de verdade é sempre
> `dados/docentes.yaml`.

### Páginas individuais e resumos automáticos

Cada docente tem uma página própria em `/docentes/<slug>/`, gerada pelo *content adapter*
`sites/<curso>/content/docentes/_content.gotmpl`. O cartão inteiro é clicável; os badges de ORCID e
Lattes continuam funcionando como links independentes.

O resumo acadêmico é composto automaticamente a partir de duas fontes públicas:

- **ORCID** (`https://pub.orcid.org/v3.0/<id>/record`): biografia, formação, atuação, palavras-chave
  e produções recentes.
- **Lattes**: a API do Busca Textual fornece a **biografia** (`DADOS-GERAIS → RESUMO-CV`) e a
  produção bibliográfica; o espelho do DGP/CNPq fornece titulação, áreas, grupos e data de
  atualização do currículo.
  - Biografia: `.../cv/<id>/estrutura`
  - Produção: `.../cv/<id>/producao`

A biografia em português do Lattes é usada como texto principal do resumo; se não existir, o
ORCID é usado como fallback. Quando há biografia, o campo secundário `lattes_resumo` não é gerado;
formação, áreas e grupos continuam em blocos estruturados. As **cinco principais publicações** são escolhidas priorizando o marcador de relevância do Lattes,
o ano, as citações e o tipo (artigo em periódico, livro/capítulo, trabalho em anais). Se o Lattes
não retornar produção, o ORCID é usado como fallback. O script confere o nome retornado pelo Lattes
com o cadastro do docente para evitar associar um identificador errado.

O script [atualizar_resumos.py](scripts/atualizar_resumos.py) grava
`sites/<curso>/data/resumos.yaml`, preservando o resumo anterior quando uma fonte falha. O workflow
[atualizar-resumos.yml](.github/workflows/atualizar-resumos.yml) executa **mensalmente** (dia 1º, 06:00 UTC),
faz commit automático quando há mudanças e dispara a publicação.

Para atualizar manualmente:

```bash
pip install -r scripts/requirements.txt
python3 scripts/atualizar_resumos.py --dry-run   # confere sem gravar
python3 scripts/atualizar_resumos.py             # grava e permite revisar o diff
python3 scripts/atualizar_resumos.py --only-name "Hitalo Oliveira da Silva" --site ads
```

O workflow pode ser executado em **Actions → Atualizar resumos dos docentes → Run workflow**.
Ele requer que os campos `orcid` e/ou `lattes` estejam preenchidos em `dados/docentes.yaml`; sem eles, a
página mostra “Resumo acadêmico em atualização” e nenhum resumo é inventado.

> **Importante:** o site não pesquisa nomes automaticamente. O ORCID e o Lattes precisam ser
> cadastrados no YAML de cada docente; esse é o vínculo seguro entre a pessoa e o perfil público. Se a branch `main` estiver protegida, permita o
push do bot `github-actions[bot]` ou ajuste o workflow para abrir um pull request.

O resumo é uma **síntese automática** e pode conter imprecisões; a página sempre exibe as fontes e a
data de atualização, e os links para ORCID/Lattes permitem conferir os dados originais.

### Horários e distribuição docente

Cada curso tem uma página `/horarios/` com:

- o horário semanal de cada período e turma, organizado por dia da semana;
- os docentes de cada aula, com link para o perfil quando o professor faz parte do curso;
- a distribuição de disciplinas por docente no semestre e a carga horária registrada no planejamento;
- somente períodos com planilha publicada na pasta do semestre (o 1º período da turma de entrada é mantido).

As páginas individuais dos docentes também mostram as disciplinas, os dias, os horários e a carga
horária do semestre.

#### Como atualizar as planilhas

1. Crie `planilhas/<AAAA.S>/`, por exemplo `planilhas/2027.1/`.
2. Coloque na pasta a planilha de **horário geral** e a de **planejamento/distribuição docente**.
3. Rode:

   ```bash
   pip install -r scripts/requirements.txt
   python3 scripts/importar_planilhas.py --semestre 2027.1
   ```

4. Confira o diff de `sites/*/data/horarios.yaml` e `sites/*/data/distribuicao.yaml` e publique.

O workflow **Importar planilhas de horários** executa o mesmo processo automaticamente quando
arquivos são enviados para `planilhas/**`, faz commit dos YAMLs gerados e dispara a publicação.
Também pode ser executado manualmente em **Actions → Importar planilhas de horários → Run workflow**.

O script procura a aba do curso pelo nome (`ENG. DE SOFTWARE`, `ADS` etc.), a aba de resumo de
carga horária e as abas `ADS-T*` em qualquer planilha da pasta. O nome dos arquivos pode variar. A pasta
[planilhas/README.md](planilhas/README.md) tem instruções adicionais.

> Em **2026.2** a planilha de horário contém apenas Engenharia de Software. ADS ainda não tem
> turmas em andamento: a primeira turma está prevista para 2027.1. Por isso, a página de ADS
> mostra o **planejamento do 1º período de 2027.1** (abas `ADS-T*`), com as disciplinas e docentes,
> e informa que o horário semanal será publicado quando as aulas começarem.
>
> A página exibe apenas períodos cujo semestre já tem pasta/planilha publicada. O 1º período de
> 2027.1 é mantido porque sua distribuição está na planilha atual; os períodos seguintes aparecerão
> quando as pastas `planilhas/2027.2`, `2028.1` etc. forem adicionadas.

### Discentes, egressos e honrarias

A página `/discentes/` reúne:

- **turmas em andamento**, agrupadas por ano de ingresso e turma;
- **egressos**, agrupados pelo ano de conclusão;
- **honrarias**, com estudante, turma, ano e descrição;
- links opcionais de **LinkedIn, ORCID e Lattes** em cada estudante.

Os dados ficam em `sites/<curso>/data/discentes.yaml`:

```yaml
consentimento:
  termo: "termo-de-consentimento-discentes"
  versao: "2026-11-30"
  vigente: true

discentes:
  - nome: "Nome Completo"
    turma: "2026.1"
    ano_ingresso: 2026
    situacao: "cursando"        # cursando | egresso
    linkedin: "https://www.linkedin.com/in/exemplo"
    orcid: "0000-0000-0000-0000"
    lattes: "1234567890123456"

honrarias:
  - titulo: "Menção honrosa ..."
    discente: "Nome Completo"
    turma: "2026.1"
    ano: 2026
    descricao: "Descrição breve."
```

Para egressos, acrescente `ano_conclusao`. O LinkedIn aceita URL completa ou apenas o identificador;
ORCID e Lattes aceitam ID ou URL. A página é somente leitura e não cria perfis individuais.

### Janela de semestres nos horários

A página `/horarios/` mostra o **semestre vigente** e, quando existir planilha publicada,
o **imediatamente anterior** e o **imediatamente posterior**.

```bash
python3 scripts/importar_planilhas.py --vigente 2026.2
```

- A janela considera apenas semestres com pasta em `planilhas/<AAAA.S>/`.
- Sem `--vigente`, vale o semestre mais recente com pasta (ou `--semestre`, por compatibilidade).
- Cada semestre é exibido em sua própria seção, com etiqueta *Vigente*, *Anterior* ou *Seguinte*.
- A tabela de distribuição lista **apenas docentes com disciplina atribuída** naquele
  semestre; quem tem apenas carga prevista, sem aula, não aparece.
- A prévia do planejamento da primeira turma de ADS continua visível, porque o curso ainda
  não tem turma em andamento.

Os dados ficam em `data/horarios.yaml` e `data/distribuicao.yaml`, com a chave
`semestres:` (lista). O formato antigo, de um semestre só, continua aceito pelos templates.

### TCCs

A página `/tccs/` está disponível nos dois cursos e consulta o catálogo local, que pode
ser mantido em [YAML](tccs/catalogo.yaml) ou em **planilha**
(`tccs/catalogo.xlsx`). Se os dois existirem, a planilha tem prioridade. Os PDFs e documentos ficam em
`themes/ifpe-curso/static/tccs/`; os documentos genéricos são compartilhados e o material específico de Engenharia fica em `sites/engenharia-de-software/static/tccs/`.

A página exibe:

- catálogo por ano, com título, autor, orientador e coorientador;
- resumo e palavras-chave;
- link para o PDF;
- link do autor para o perfil de discente/egresso, quando houver consentimento aprovado;
- link do orientador para o perfil docente;
- documentos, fichas e modelos para download.

Cada entrada do catálogo informa o curso:

```yaml
tccs:
  - curso: "engenharia-de-software"   # ou "ads"
    titulo: "Título"
    autor: "Nome do discente"
    orientador: "Nome do docente"
    ano: 2026
    semestre: "2026.2"
    resumo: "Resumo"
    palavras_chave: ["TCC"]
    pdf: "acervo/2026.2/slug/tcc.pdf"
```

O PDF deve ser salvo em
`themes/ifpe-curso/static/tccs/acervo/<semestre>/<slug>/tcc.pdf`.

Para quem não usa YAML, o catálogo pode ser preenchido na planilha
[modelo-catalogo.xlsx](themes/ifpe-curso/static/tccs/modelo-catalogo.xlsx), salva como
`tccs/catalogo.xlsx`. O modelo tem lista suspensa de curso, aba de instruções e aceita
autores separados por `;` para duplas ou grupos.

Atualização:

```bash
python3 scripts/vincular_tccs.py
./scripts/build.sh
```

O workflow [atualizar-tccs.yml](.github/workflows/atualizar-tccs.yml) roda quando o catálogo
ou os arquivos de TCC mudam, e também mensalmente/manualmente.

A auditoria do fluxo verifica catálogo, PDF final, seções do trabalho, vínculos e termos
assinados:

```bash
python3 scripts/avaliar_tccs.py
```

No CI, o workflow [validar-tccs.yml](.github/workflows/validar-tccs.yml) audita apenas a
parte pública, com `--sem-termos`. Os termos assinados ficam em `tccs/processos/`, pasta
privada e ignorada pelo Git.

Os documentos originais do antigo repositório foram importados; consulte
[docs/tccs/README.md](docs/tccs/README.md).

> O catálogo começa vazio. Nenhum TCC fictício foi incluído.

### Discentes: agregados e relação nominal

A página `/discentes/` publica **dois níveis distintos**, com bases legais diferentes:

| Nível | Conteúdo | Base legal | Depende de termo? |
| --- | --- | --- | --- |
| Panorama | totais por ano e por turma, em curso, egressos, turmas | LGPD, art. 12 (dado agregado não identificável) | Não |
| Relação nominal | nome, turma, situação, foto, links, honrarias | LGPD, art. 7º, I (consentimento) + LAI, art. 31, §1º, II | Sim |

O panorama é publicado sempre, inclusive quando o termo não está vigente. A relação
nominal só aparece com termo vigente **e** consentimento individual aprovado para a
versão corrente.

Motivo: nome, turma e ano de ingresso **não são dados sensíveis** (LGPD, art. 5º, II),
mas continuam sendo dados pessoais. Como não há previsão legal que obrigue o portal a
publicar relação nominal de discentes, a divulgação aberta depende de consentimento
expresso, nos termos do art. 31 da Lei de Acesso à Informação.

Para ocultar também os totais, use `agregados: false` em `data/discentes.yaml`.

Campos que **não** devem ser publicados em nenhum nível: CPF, matrícula, endereço,
telefone, e-mail pessoal, notas, e situação de evasão ou reprovação.

### Catálogo por planilha: docentes, discentes e TCCs

Os três catálogos aceitam uma **planilha local como entrada opcional**. Ela nunca é
versionada: o que vai para o repositório é o YAML convertido.

| Catálogo | Planilha (privada) | YAML versionado | Comando |
| --- | --- | --- | --- |
| Docentes | `docentes/catalogo.xlsx` | `dados/docentes.yaml` | `sincronizar_docentes.py --converter` |
| Discentes | `discentes/catalogo.xlsx` | `sites/*/data/discentes*.yaml` | `sincronizar_discentes.py` |
| TCCs | `tccs/catalogo.xlsx` | `tccs/catalogo.yaml` | `vincular_tccs.py --converter` |

Gere qualquer modelo com `--gerar-modelo`:

```bash
python3 scripts/sincronizar_docentes.py --gerar-modelo
python3 scripts/sincronizar_discentes.py --gerar-modelo
python3 scripts/vincular_tccs.py --gerar-modelo
```

A conversão é **explícita**: sem `--converter`, docentes e TCCs usam o YAML e apenas avisam
que existe uma planilha. Discentes usa a planilha automaticamente, porque a saída dela é o
próprio YAML do site.

Todas as conversões seguem as mesmas regras:

- campos preenchidos na planilha atualizam o YAML;
- células vazias preservam o valor existente (foto, posição, identificadores);
- registros ausentes da planilha são mantidos, salvo `--remover-ausentes`;
- cada execução lista o que entrou, mudou, permaneceu ou saiu;
- `--dry-run` mostra o resultado sem gravar.

### Cadastro de discentes por planilha privada

A planilha é privada e o YAML público é **filtrado**: só entram estudantes com consentimento
aprovado. Os totais vão para um arquivo separado, apenas com números.

```text
discentes/catalogo.xlsx                        # privado (ignorado pelo Git)
        │
        ▼  sincronizar_discentes.py
sites/<curso>/data/discentes.yaml              # apenas autorizados
sites/<curso>/data/discentes_agregados.yaml    # apenas contagens
```

O script [verificar_privacidade.py](scripts/verificar_privacidade.py) falha se algum nome
aparecer no YAML público sem autorização vigente. Ele roda no `check.sh` e no deploy.

A planilha de trabalho fica em `discentes/catalogo.xlsx`, **ignorada pelo Git** para não
expor dados pessoais. O que é versionado é apenas o YAML gerado.

```bash
python3 scripts/sincronizar_discentes.py --gerar-modelo     # cria o modelo vazio
python3 scripts/sincronizar_discentes.py --dry-run          # mostra o diff
python3 scripts/sincronizar_discentes.py                    # grava os YAMLs
```

A conversão compara com o YAML existente:

- registros novos são adicionados;
- registros existentes recebem apenas os campos preenchidos na planilha;
- células vazias preservam o valor do YAML, como a foto cadastrada pelo importador;
- registros ausentes da planilha são mantidos, salvo `--remover-ausentes`;
- o bloco `consentimento` é sempre preservado.

O único campo sensível à grafia é o **nome**, usado para localizar a autorização em
`data/consentimentos.yaml`. A comparação é feita por slug, tolerando acentos e caixa.

A conversão é uma etapa **local e explícita**: `build.sh`, `dev.sh` e o deploy não a executam,
porque a planilha não existe no repositório. Instruções completas em
[docs/discentes/README.md](docs/discentes/README.md).

### TAEs (equipe técnico-administrativa)

Os servidores técnico-administrativos ficam em [dados/taes.yaml](dados/taes.yaml), com a
mesma lógica do corpo docente: um campo `cursos` indica em quais cursos a pessoa atua.

```yaml
taes:
  - nome: "Nome Completo"
    cargo: "Técnico em Assuntos Educacionais"
    setor: "Secretaria Acadêmica"
    cursos: [ads, engenharia-de-software]
    email: "secretaria@belojardim.ifpe.edu.br"
    telefone: "(81) 3726-8700"
    atendimento: "Segunda a sexta, das 8h às 12h"
    atribuicoes: "Matrícula, histórico escolar e declarações."
```

Depois de editar:

```bash
python3 scripts/sincronizar_taes.py
```

O script gera `sites/<curso>/data/taes.yaml` com apenas quem atua no curso e valida
nomes duplicados, ausência de cursos e identificadores inválidos. O script roda no
`build.sh`, no `dev.sh` e no deploy.

A lista aparece como seção **Equipe técnico-administrativa** dentro de
`/gestao-e-estrutura/`, não como item de menu próprio: o menu já tem 13 itens e os TAEs
fazem parte da estrutura administrativa, ao lado de coordenação, NDE e colegiado.

Cada servidor vira um cartão com cargo, setor, atribuições, e-mail, telefone e horário de
atendimento. Sem registros, a seção mostra o aviso de atualização.

**Fotos:** salve em `fotos/taes/<slug-do-nome>.jpg` e rode `python3 scripts/importar_fotos.py`.
O script copia para `themes/ifpe-curso/assets/img/taes/`, grava o campo `foto` em
`dados/taes.yaml` e o Hugo gera o recorte quadrado em WebP. `foto_posicao` ajusta o
enquadramento (Center, Top, Bottom, Left, Right, Smart).

Campos opcionais: `foto`, `foto_posicao`, `lattes` e `orcid`.

### Consentimento por discente

A relação nominal tem dois níveis de proteção:

1. **Termo institucional publicado e vigente**, configurado em `data/discentes.yaml`.
2. **Consentimento individual aprovado**, gerado em `data/consentimentos.yaml`.

O termo publicado é apenas o modelo. Cada estudante deve assinar uma via; a coordenação
mantém essa via em armazenamento restrito. O site recebe somente os campos públicos
necessários: nome, versão, data, protocolo e permissões de foto/links.

Configuração do termo:

```yaml
consentimento:
  termo: "termo-de-consentimento-discentes"
  versao: "2026-11-30"
  vigente: true
```

Registro público gerado:

```yaml
versao: "2026-11-30"
discentes:
  - nome: "Nome Completo"
    autorizado: true
    versao: "2026-11-30"
    data: "2026-11-30"
    protocolo: "2026.2-001"
    foto: true
    links: false
```

O discente só é exibido se o termo global estiver vigente, o registro individual estiver
autorizado e a versão coincidir com a versão atual. A foto só aparece se `foto: true`; os
links acadêmicos só aparecem se `links: true`. Honrarias de estudantes sem consentimento
aprovado também são omitidas.

### Processamento dos termos assinados

A pasta `termos/` é **privada e ignorada pelo Git**. Ela contém os documentos assinados:

```text
termos/ads/*.pdf
termos/engenharia-de-software/*.docx
```

1. Extrair e consolidar:

```bash
pip install -r scripts/requirements.txt
python3 scripts/processar_termos.py
```

Gera `termos/consolidado-consentimentos.xlsx` com nome, turma, autorização, foto, links,
versão, data, protocolo e status.

2. Revisar a planilha e marcar cada linha como `Aprovado`, `Rejeitado` ou `Revisar`.
   A aprovação humana é obrigatória; a extração não publica automaticamente.

3. Publicar os aprovados:

```bash
python3 scripts/processar_termos.py --publicar
```

Isso gera `sites/<curso>/data/consentimentos.yaml` sem os arquivos assinados, sem assinaturas
e sem nomes de documentos. Depois, faça o build/deploy normal.

O modelo de termo está em [termos/modelo/modelo-termo-consentimento.txt](termos/modelo/modelo-termo-consentimento.txt)
e as instruções em [termos/README.md](termos/README.md).

> PDFs digitalizados sem camada de texto são marcados para revisão manual. O processo não
> valida juridicamente assinaturas nem substitui a conferência da coordenação. Mantenha os
> termos assinados fora do repositório público e em conformidade com a LGPD.

As páginas narrativas ficam em `sites/<curso>/content/*.md`. Elas usam shortcodes para inserir os blocos de dados:

```markdown
{{< carga-horaria >}}
{{< acessos >}}
{{< docentes >}}
{{< documentos >}}
{{< legislacao >}}
{{< infraestrutura >}}
{{< gestao >}}
{{< contato >}}
{{< competencias >}}
{{< atuacao >}}
{{< callout tipo="info" titulo="Título" >}}
Texto do aviso.
{{< /callout >}}
```

Links internos podem ser escritos normalmente em Markdown (`[matriz](/matriz/)`); um *render hook* prefixa o caminho correto do site no Pages.

## Documentos em PDF

Os PPCs completos (resoluções com anexo) já estão publicados:

- `sites/ads/static/documentos/resolucao-consup-379-2026-ppc-ads.pdf` (~19 MB)
- `sites/engenharia-de-software/static/documentos/resolucao-consup-368-2026-ppc-engenharia-de-software.pdf` (~21 MB)

Os demais regulamentos (TCC, atividades complementares, extensão e OAI) estão listados sem arquivo e aparecem como “Em atualização”. Para publicá-los, coloque o PDF em `static/documentos/` e informe o caminho em `data/documentos.yaml`.

> Observação: os PDFs são grandes. Se o repositório precisar ser mais leve, remova-os de `static/documentos/` e ajuste/omita o campo `arquivo`; o cartão continuará visível.

## Publicação no GitHub Pages

1. Crie o repositório `ifpebj-ti/sites-cursos` (ou use outro nome).
2. Se o nome/organização mudar, ajuste o `baseURL` nos três arquivos:
   - `sites/portal/hugo.toml`
   - `sites/ads/hugo.toml`
   - `sites/engenharia-de-software/hugo.toml`
   e o campo `site.repo` em `sites/*/data/curso.yaml`.
3. Envie o projeto para a branch `main`.
4. No GitHub, acesse **Settings → Pages** e selecione **Source: GitHub Actions**.
5. O workflow `.github/workflows/deploy.yml` executa a cada push em `main` (ou manualmente em **Actions → Deploy (GitHub Pages) → Run workflow**).

O workflow:

- instala o Hugo Extended 0.154.5;
- gera o portal em `dist/`, ADS em `dist/ads/` e Engenharia em `dist/engenharia-de-software/`;
- adiciona `.nojekyll`;
- publica o artefato no Pages.

O `baseURL` do deploy é obtido automaticamente de `actions/configure-pages`, portanto o mesmo workflow funciona em repositórios com nomes diferentes e em domínio personalizado.

## Verificações e manutenção

- **Links internos:** `./scripts/check.sh` falha se houver link quebrado. O verificador usa o prefixo
  `/sites-cursos` por padrão; se o repositório tiver outro nome, rode
  `python3 scripts/check_links.py public /novo-prefixo`.
- **HTML/JS:** a matriz foi testada em Chrome headless com 1440 px e 390 px, sem erros de console e sem rolagem horizontal indevida na página.
- **Sem JavaScript:** a página `componentes/` oferece a tabela completa e o ementário.
- **Impressão:** a página de componentes foi pensada para impressão; a matriz exibe uma mensagem para usar a tabela completa.
- **Placeholders conhecidos:** regulamentos sem PDF, dados ausentes de alguns docentes (tempo de docência/áreas) e a lista de docentes de ADS inclui professores que podem não estar no PPC atual. Revise esses pontos com a coordenação antes de divulgar amplamente.

## Acessibilidade

- Estrutura semântica com `header`, `nav`, `main`, `section`, `table` e títulos hierárquicos.
- Link “Pular para o conteúdo”.
- Foco visível em todos os controles; cartões da matriz são `<button>`.
- Inspetor com `aria-live` e status de seleção/filtros anunciado.
- Contraste de texto conforme WCAG AA nas cores institucionais usadas.
- Respeito a `prefers-reduced-motion`.
- Gráficos acompanhados de texto e valores; barras são botões com rótulo.
- Tabelas com `caption`, `scope` e cabeçalhos.

## Próximos passos sugeridos

1. Preencher `orcid` e/ou `lattes` em `dados/docentes.yaml` para ativar os resumos automáticos.
2. Revisar com a coordenação os dados de docentes, NDE e colegiado que ainda não constam no PPC.
3. Publicar os PDFs dos regulamentos de TCC, atividades complementares, extensão e OAI.
4. Atualizar `site.atualizado_em` em `sites/*/data/curso.yaml` a cada revisão editorial.
5. Configurar domínio personalizado no GitHub Pages, se desejado (o `baseURL` do workflow se adapta
   automaticamente ao domínio informado pelo Pages).

## Marca e identidade visual

O logotipo oficial do IFPE é usado no cabeçalho e no rodapé dos três portais, preservando as cores e as proporções do arquivo institucional. A versão aplicada foi obtida no portal do IFPE:

- Arquivo: `https://portal.ifpe.edu.br/wp-content/themes/ifrs-portal-theme-b1/img/ifpe.png`
- Manual de Identidade Visual do IFPE, com as versões por campus (incluindo o Campus Belo Jardim): `https://portal.ifpe.edu.br/pesqueira/comunicacao/manual-de-identidade-visual/`

O símbolo (conjunto de quadrados) foi recortado do mesmo arquivo para gerar o favicon e o ícone de toque, sem alteração das cores. O logo é exibido sobre fundo branco; no rodapé, aparece em um cartão branco para manter a legibilidade. Se a instituição publicar uma versão oficial em negativo, ela pode substituir o arquivo `themes/ifpe-curso/static/img/logo-ifpe.png` sem mudanças no layout.

## Créditos e licença

- Conteúdo acadêmico e documentos institucionais: IFPE Campus Belo Jardim.
- Projeto e tema Hugo: coordenação dos cursos (uso interno), licença MIT para o código (ver `LICENSE`).
- Tipografia: IBM Plex Sans e IBM Plex Mono (Google Fonts).
- Ícones desenhados localmente a partir de formas simples, sem dependência de CDN.
