# Processamento de termos de consentimento

Esta pasta é **privada**. Os termos assinados e a planilha consolidada não devem ser
versionados nem publicados.

## Organização

```text
termos/
├── ads/
│   ├── termo-ana-beatriz.pdf
│   └── termo-carlos-eduardo.docx
├── engenharia-de-software/
│   └── termo-maria-silva.pdf
├── modelo/
│   ├── modelo-termo-consentimento-discente.docx      # editável, maior de 18 anos
│   ├── modelo-termo-consentimento-responsavel.docx   # editável, menor de 18 anos
│   ├── modelo-termo-consentimento-discente.odt
│   ├── modelo-termo-consentimento-responsavel.odt
│   └── modelo-termo-consentimento.txt                # versão mínima em texto
└── consolidado-consentimentos.xlsx   # gerado, privado
```

A subpasta do curso define o curso do termo. Formatos aceitos: PDF com texto, DOCX e TXT.
PDFs digitalizados sem texto precisam de revisão e preenchimento manual na planilha.

## Modelos do termo

O modelo editável é gerado por script, a partir da versão do termo cadastrada em
`sites/<curso>/data/consentimentos.yaml` (hoje `2026-11-30`):

```bash
pip install python-docx
python3 scripts/gerar_modelo_termo.py
```

O texto segue a *Declaração de Autorização de Uso de Imagem e Voz para fins
institucionais* do IFPE e a LGPD (Lei nº 13.709/2018), adaptada para a publicação
de dados no portal do curso.

Os rótulos dos campos são exatamente os que `scripts/processar_termos.py` reconhece
(`Nome completo`, `Turma`, as três linhas de autorização, `Versão do termo`, `Data`
e `Protocolo`), sempre em parágrafo próprio e com o valor na mesma linha. Por isso
**não converta o formulário em tabela**: o extrator lê cada célula como uma linha
separada e deixa de encontrar os valores.

Os modelos também ficam disponíveis para download no portal, em
`/documentos/modelo-termo-consentimento-*.docx`, copiados para `sites/<curso>/static/documentos/`.

Este documento é uma minuta: deve ser validado pelo Encarregado de Tratamento de
Dados Pessoais e pelo jurídico do IFPE antes de uso oficial.

## 1. Extrair e consolidar

```bash
pip install -r scripts/requirements.txt
python3 scripts/processar_termos.py
```

Gera `termos/consolidado-consentimentos.xlsx` com uma linha por arquivo.

## 2. Revisar

Na planilha, confira os dados e altere a coluna **Status** para:

- `Aprovado` — termo assinado e correto;
- `Rejeitado` — recusa ou documento inválido;
- `Revisar` — pendente.

Também ajuste **Autorizado**, **Foto** e **Links** para `SIM`/`NÃO`, se necessário.
Somente linhas `Aprovado` com `Autorizado=SIM` e versão vigente serão publicadas.

## 3. Publicar no site

```bash
python3 scripts/processar_termos.py --publicar
```

Isso gera `sites/<curso>/data/consentimentos.yaml`, sem nomes de arquivos, assinaturas
ou outros dados sensíveis. A página de discentes passa a liberar somente os alunos
com consentimento aprovado, foto autorizada e links autorizados.

## Observações

- A planilha é preservada entre execuções para manter o Status revisado e as correções
  feitas em linhas já aprovadas/rejeitadas. Se um termo aprovado for substituído, mude
  o Status para `Revisar` antes de processar novamente.
- O PDF assinado é a evidência; mantenha-o em armazenamento institucional restrito.
- A versão do termo precisa coincidir com `consentimento.versao` em
  `sites/<curso>/data/discentes.yaml`.
- Este processo não julga a validade jurídica da assinatura; a revisão humana é obrigatória.
