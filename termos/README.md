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
│   └── modelo-termo-consentimento.txt
└── consolidado-consentimentos.xlsx   # gerado, privado
```

A subpasta do curso define o curso do termo. Formatos aceitos: PDF com texto, DOCX e TXT.
PDFs digitalizados sem texto precisam de revisão e preenchimento manual na planilha.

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
