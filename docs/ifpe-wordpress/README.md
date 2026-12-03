# Pacote para o site do IFPE (WordPress)

Além do deploy no GitHub Pages, o repositório gera um **pacote estático** com os
mesmos três sites, pensado para ser absorvido pelo site institucional em WordPress.

```bash
./scripts/build_ifpe.sh
```

Saída:

```text
dist/ifpe/             conteúdo pronto para upload
dist/ifpe-portais.zip  pacote para enviar ao setor responsável
```

Conteúdo:

```text
dist/ifpe/
├── index.html                  portal dos cursos
├── ads/                        Tecnologia em ADS
├── engenharia-de-software/     Engenharia de Software
└── LEIA-ME.txt                 instruções para quem for publicar
```

## Dois modos de compilação

### Portátil (padrão)

```bash
./scripts/build_ifpe.sh
```

Os links ficam **relativos**, então o pacote funciona em qualquer pasta, inclusive
`/belojardim/cursos/`, `/cursos/` ou `/wp-content/uploads/portais/`.

Ideal quando o caminho final ainda não está definido.

### Com endereço definitivo

```bash
BASE_URL=https://portal.ifpe.edu.br/belojardim/cursos/ ./scripts/build_ifpe.sh
```

Os links, as URLs canônicas e as imagens de compartilhamento apontam para o endereço
final. É o modo recomendado quando o destino já é conhecido, porque melhora SEO e o
compartilhamento em redes sociais.

## Como integrar ao WordPress

### Opção 1 — subdiretório (recomendada)

1. Envie o conteúdo de `dist/ifpe/` para um subdiretório do site, por exemplo
   `/belojardim/cursos/`, via FTP ou gerenciador de arquivos do WordPress.
   Uma pasta em `/wp-content/uploads/` também funciona.
2. Acesse `https://portal.ifpe.edu.br/belojardim/cursos/`.

É a opção que preserva tudo: matriz interativa com filtros, busca, tabelas de horários,
perfis de docentes, catálogo de TCCs e downloads.

### Opção 2 — iframe em uma página do WordPress

1. Envie a pasta como na opção 1.
2. Crie a página no WordPress e insira um bloco **HTML personalizado**:

```html
<iframe src="/belojardim/cursos/" title="Portais dos cursos"
        style="width:100%;height:85vh;border:0" loading="lazy"></iframe>
```

Útil quando o tema do campus precisa manter cabeçalho, menu e rodapé próprios.
O conteúdo fica isolado, então o WordPress não interfere no CSS.

### Opção 3 — importar o conteúdo como páginas (WXR)

O script [gerar_wxr.py](../../scripts/gerar_wxr.py) monta um arquivo **WXR**, o formato
aceito pelo plugin oficial *WordPress Importer*. Cada página do pacote se torna uma página
do WordPress, com a mesma hierarquia:

```text
cursos
├── ads
│   ├── matriz
│   ├── docentes
│   └── ...
└── engenharia-de-software
    └── ...
```

Gerar:

```bash
./scripts/build_ifpe.sh
python3 scripts/gerar_wxr.py \
  --base-url https://portal.ifpe.edu.br/belojardim/cursos/
```

Saída: `dist/portais-cursos.wxr` (5,6 MB, 79 páginas).

Importar:

1. No WordPress, instale o plugin **WordPress Importer**
   (*Ferramentas → Importar → WordPress*).
2. Envie o `.wxr`.
3. Atribua as páginas a um usuário com perfil **Administrador**.
4. Marque **Baixar e importar anexos** para trazer as imagens.
5. Revise antes de publicar: para importar como rascunho, use `--rascunho`.

#### O que o arquivo contém

| Item | Como vai |
| --- | --- |
| Páginas | 79, com hierarquia preservada |
| Conteúdo | HTML de `<main>`, sem cabeçalho e rodapé do portal |
| CSS | embutido em `<style>` em cada página (63 KB por página) |
| JavaScript | embutido em base64 ao final do conteúdo, inclusive os da matriz |
| Dados da matriz | bloco JSON em base64, reconstruído antes do script |
| Fontes | link do Google Fonts preservado |
| Imagens | URLs absolutas, importadas como anexos |
| Links internos | reescritos para o endereço final |

O CSS embutido faz a página ficar visualmente igual ao portal mesmo sem alterar o tema do
WordPress. Em troca, o HTML fica grande e o conteúdo não é editável como blocos nativos.

#### Teste real (WordPress 6.7.2 + MariaDB 11)

O fluxo foi validado em uma instalação local limpa, com o plugin oficial
*WordPress Importer*:

| Verificação | Resultado |
| --- | --- |
| Páginas importadas | 79 de 79 |
| URLs respondendo 200 | 79 de 79 |
| Hierarquia (`cursos → ads → matriz`) | preservada |
| Anexos baixados | sim, com miniaturas |
| Imagens reescritas para `/wp-content/uploads/` | sim |
| CSS aplicado | sim |
| Matriz curricular interativa | funciona (filtros, busca, grade) |
| Portal e páginas de curso em duas colunas | sim, após o ajuste de largura |

Quatro problemas apareceram no teste e estão corrigidos no gerador:

1. **Títulos repetidos**: o importador descarta página cujo título + data já
   existe. Como "Matriz curricular" aparece nos dois cursos, 30 páginas eram
   perdidas. O gerador agora qualifica o título repetido (`Matriz curricular — ADS`).
2. **Slugs com sufixo**: filhos eram processados antes do pai, então o WordPress
   criava `docentes-2`. As páginas agora saem ordenadas por profundidade.
3. **`wpautop` quebrando o JSON**: o WordPress envolvia `<script>` em `<p>`. O
   conteúdo vai dentro de um bloco `<!-- wp:html -->`.
4. **`&` virando `&#038;`**: o `wptexturize` transforma `&` em `&#038;` dentro do
   conteúdo, o que quebrava `&&` no JavaScript. O JS e o JSON vão em **base64**,
   decodificados por um carregador mínimo. Use `--js inline` para desativar.

5. **Largura do conteúdo**: o tema do WordPress limita a coluna de conteúdo, o
   que espremia as grades de duas colunas do portal (hero do curso, ficha rápida)
   e deixava o texto com uma letra por linha. O gerador inclui um `<style>` que
   libera a largura dentro do conteúdo importado. Use `--sem-ajuste` para desativar.

Com o ajuste, portal e páginas de curso voltam a renderizar em duas colunas.

> Em rede privada, o WordPress bloqueia o download de anexos por proteção SSRF
> (`http_request_host_is_external`). Em produção, com URL pública, isso não ocorre.
> Para testar localmente, libere o host com um mu-plugin.

#### O que não funciona bem

- **Edição posterior**: o conteúdo é um bloco HTML grande, não blocos do Gutenberg.
- **Aparência**: o CSS do portal convive com o CSS do tema; pode haver conflito de estilos
  globais (`body`, tipografia, botões).
- **Menu e rodapé**: continuam sendo do WordPress; o portal importado não traz os seus.
- **Imagens**: só são importadas se estiverem acessíveis na URL informada durante a
  importação. Se o pacote ainda não estiver publicado, use o GitHub Pages como origem:

```bash
python3 scripts/gerar_wxr.py \
  --base-url https://portal.ifpe.edu.br/belojardim/cursos/ \
  --imagens-base https://ifpebj-ti.github.io/sites-cursos/
```

- **Permissão**: embutir `<style>` e `<script>` exige a capacidade `unfiltered_html`, que
  só administradores têm por padrão. Em instalações com restrição, o WordPress remove
  essas tags na importação.

#### Quando essa opção faz sentido

Quando a exigência institucional é que o conteúdo seja **editável dentro do WordPress**, e
não a fidelidade do portal. Nesse cenário, o mais equilibrado é híbrido: importar por WXR
apenas as páginas narrativas (sobre o curso, perfil do egresso, legislação, informações
básicas) e manter a matriz interativa, os horários e os perfis como subdiretório estático.

#### Flags úteis

```bash
--rascunho            importa como rascunho
--css link            referencia o CSS do pacote em vez de embutir (arquivo menor)
--sem-js              não embute JavaScript
--prefixo cursos-     prefixa os slugs para evitar conflito com páginas existentes
--entrada/saida       caminhos alternativos
```

## O que muda em relação ao build do GitHub Pages

| Item | GitHub Pages | Pacote IFPE |
| --- | --- | --- |
| Endereço | `https://ifpebj-ti.github.io/sites-cursos/` | definido no upload |
| Links | absolutos com prefixo | relativos (ou absolutos com `BASE_URL`) |
| `robots.txt` e `sitemap.xml` | incluídos | removidos, para não competir com o WordPress |
| Conversão de discentes | não roda | não roda (ação local e explícita) |

## Tamanho

O pacote tem cerca de **39 MB**, dos quais **38,6 MB** são os dois PPCs em PDF
(20,0 MB de Engenharia e 18,6 MB de ADS).

Se o limite de upload for menor, gere o pacote sem os arquivos acima de 10 MB:

```bash
EXCLUIR_GRANDES=1 ./scripts/build_ifpe.sh
```

Nesse caso, os links para esses PDFs deixam de funcionar na página de documentos.
Alternativa melhor: hospedar os PPCs na biblioteca de mídia do WordPress e apontar os
links para lá.

## Verificação

```bash
# confere os links internos do pacote
python3 scripts/check_links.py dist/ifpe ""

# confere visualmente em um subdiretório
mkdir -p .serve/belojardim
ln -sfn ../../dist/ifpe .serve/belojardim/cursos
python3 -m http.server 8080 --directory .serve
# abra http://localhost:8080/belojardim/cursos/
```

## Limitações

- É um site estático: não há PHP, banco de dados nem área administrativa.
- Formulários, comentários e busca global continuam sendo do WordPress.
- Não há cookies próprios nem envio de dados pessoais a terceiros; as fontes vêm do
  Google Fonts.
- Conteúdo de discentes depende de consentimento aprovado (LGPD), igual ao site publicado
  no GitHub Pages.
