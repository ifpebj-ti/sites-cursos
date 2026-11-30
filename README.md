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
- Página **Componentes curriculares** com tabela completa por período e ementário em `<details>` (funciona sem JavaScript e é adequada para impressão).
- Identidade visual institucional: logotipo oficial do IFPE no cabeçalho e no rodapé, favicon derivado do símbolo e imagens Open Graph com a marca.
- Páginas 404, `robots.txt`, `sitemap.xml`, Open Graph, dados estruturados (Schema.org `Course`) e favicon.
- Acessibilidade: link de pular conteúdo, foco visível, navegação por teclado, `aria-live` no inspetor, contraste, respeito a `prefers-reduced-motion`.
- Deploy automatizado com GitHub Actions.

## Estrutura do repositório

```text
.
├── .github/workflows/deploy.yml     # build dos três sites e publicação no Pages
├── scripts/
│   ├── build.sh                     # gera public/ no mesmo formato do CI
│   ├── dev.sh                       # pré-visualização local
│   ├── check.sh                     # build + verificação de links
│   └── check_links.py
├── sites/
│   ├── portal/                      # portal de entrada
│   ├── ads/                         # site de ADS
│   └── engenharia-de-software/      # site de Engenharia de Software
└── themes/ifpe-curso/               # tema compartilhado (CSS, JS, layouts, shortcodes)
```

Cada site tem a mesma organização interna:

```text
sites/ads/
├── hugo.toml
├── content/                         # páginas em Markdown
├── data/                            # dados editáveis em YAML
│   ├── curso.yaml                   # nome, resolução, KPIs, navegação, links
│   ├── matriz.yaml                  # matriz curricular (fonte única)
│   ├── docentes.yaml
│   ├── documentos.yaml
│   ├── legislacao.yaml
│   ├── infraestrutura.yaml
│   ├── perfil.yaml
│   ├── carga_horaria.yaml
│   ├── acessos.yaml
│   └── gestao.yaml
└── static/
    ├── documentos/                  # PDFs disponíveis para download
    └── img/                         # Open Graph, logo e fotos em img/docentes/
```

## Pré-visualização local

Requisitos: **Hugo Extended 0.154.5** (ou superior) e Python 3 para o verificador de links.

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
| `data/docentes.yaml` | Nome, titulação, regime, tempo de docência, áreas de atuação e, opcionalmente, ORCID, Lattes e foto. Use `coordenador: true` para destacar a coordenação. Dados revisados em 30/11/2026 com base nas informações enviadas pela coordenação. |
| `data/documentos.yaml` | Título, descrição, ato normativo e `arquivo` (caminho dentro de `static/`, ex.: `documentos/arquivo.pdf`). Sem `arquivo`, o cartão aparece como “Em atualização”. |
| `data/legislacao.yaml` | Grupos de normas e links externos. |
| `data/infraestrutura.yaml` | Salas, laboratórios, biblioteca e acessibilidade. |
| `data/perfil.yaml` | Competências do egresso e campos de atuação. |
| `data/carga_horaria.yaml` | Quadro de integralização exibido nas informações básicas e na matriz. |
| `data/acessos.yaml` | Formas de ingresso. |
| `data/gestao.yaml` | Coordenação, NDE, colegiado e contato. |

### Fotos e links acadêmicos dos docentes

O cadastro de cada docente aceita três campos opcionais:

```yaml
  - nome: "Guilherme José de Carvalho Cavalcanti"
    titulacao: "Doutorado"
    regime: "Dedicação Exclusiva"
    tempo: 7
    areas: "Desenvolvimento colaborativo de software"
    orcid: "0000-0002-1825-0097"                    # ID ou URL completa
    lattes: "http://lattes.cnpq.br/1234567890123456" # ID ou URL completa
    foto: "img/docentes/guilherme-cavalcanti.jpg"    # caminho dentro de static/
```

- **`orcid`**: aceita o iD (`0000-...`) ou a URL completa. O template monta `https://orcid.org/...` quando necessário.
- **`lattes`**: aceita o identificador numérico ou a URL completa. O template monta `http://lattes.cnpq.br/...` quando necessário.
- **`foto`**: caminho relativo à pasta `static/` do site. Exemplo: `img/docentes/nome.jpg`. Use imagem quadrada (recomendado 400×400 px), em JPG, PNG ou WebP, com nome de arquivo sem espaços. Sem foto, o cartão mostra as iniciais do docente.
- Os links de ORCID e Lattes abrem em nova aba e só aparecem quando o campo correspondente está preenchido.
- Se a foto não carregar, o `portal.js` remove a imagem e revela as iniciais como fallback.
- Para um docente que atua nos dois cursos, copie a foto para `sites/ads/static/img/docentes/` e `sites/engenharia-de-software/static/img/docentes/` (ou use `themes/ifpe-curso/static/img/docentes/` para uma única cópia compartilhada).
- Fotos de pessoas devem ser publicadas com autorização e em conformidade com a LGPD.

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

1. Revisar com a coordenação os dados de docentes, NDE e colegiado que ainda não constam no PPC.
2. Publicar os PDFs dos regulamentos de TCC, atividades complementares, extensão e OAI.
3. Atualizar `site.atualizado_em` em `sites/*/data/curso.yaml` a cada revisão editorial.
4. Configurar domínio personalizado no GitHub Pages, se desejado (o `baseURL` do workflow se adapta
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
