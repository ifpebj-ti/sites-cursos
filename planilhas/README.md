# Planilhas de horários e distribuição docente

Cada semestre letivo tem uma pasta própria, nomeada no formato `AAAA.S`:

```text
planilhas/
└── 2026.2/
    ├── HORÁRIO GERAL 2026.2.xlsx
    └── PLANEJAMENTO docentes TI - 8 períodos.xlsx
```

## Como atualizar

1. Crie a pasta do semestre, por exemplo `planilhas/2027.1/`.
2. Coloque nela as duas planilhas:
   - a planilha de **horário geral**, com a aba do curso (ex.: `ENG. DE SOFTWARE ...`);
   - a planilha de **planejamento/distribuição de cargas docentes**.
3. Rode:

   ```bash
   python3 scripts/importar_planilhas.py --semestre 2027.1
   ```

   ou deixe o workflow **Importar planilhas de horários** executar automaticamente
   quando os arquivos forem enviados ao repositório.

O script extrai:

- o horário semanal das turmas para `sites/*/data/horarios.yaml`;
- a distribuição real por docente para `sites/*/data/distribuicao.yaml`;
- o planejamento da primeira turma de ADS (abas `ADS-T*`, especialmente
  `ADS-T1-2027.1`) para `sites/ads/data/planejamento.yaml`.

O planejamento de ADS mostra apenas o período de entrada (2027.1) enquanto não existirem
pastas como `planilhas/2027.2/`, `planilhas/2028.1/` etc. Quando a pasta do semestre é
adicionada, o período correspondente passa a ser publicado.

## Observações

- O nome dos arquivos pode variar; o script identifica a planilha pelas abas.
- A aba de horário do curso precisa conter o nome do curso (ex.: `ENG. DE SOFTWARE`).
- Em 2026.2 a planilha de horário contém apenas Engenharia de Software. A primeira
  turma de ADS está prevista para 2027.1; sua distribuição planejada já é lida das
  abas `ADS-T*`.
- Os arquivos originais ficam versionados para auditoria e conferência.
