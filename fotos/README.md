# Fotos de docentes e discentes

Coloque os arquivos originais nesta pasta. O script copia para `assets/`, normaliza o
nome pelo slug da pessoa e atualiza automaticamente o campo `foto` nos YAMLs.

## Docentes

```text
fotos/docentes/<slug-do-docente>.jpg
```

Exemplo:

```text
fotos/docentes/karlucy-farias-de-sousa.jpg
```

O destino é `themes/ifpe-curso/assets/img/docentes/`, compartilhado pelos dois cursos.

## Discentes

```text
fotos/discentes/ads/<slug-do-discente>.jpg
fotos/discentes/engenharia-de-software/<slug-do-discente>.jpg
```

Exemplo:

```text
fotos/discentes/ads/ana-beatriz-de-lima.jpg
```

O destino é `sites/<curso>/assets/img/discentes/`.

## Executar

```bash
python3 scripts/importar_fotos.py
```

Ou simplesmente rode `./scripts/build.sh`: a importação acontece antes do build.

- Extensões aceitas: JPG, JPEG, PNG e WebP.
- Use o mesmo slug que aparece na URL do perfil.
- O recorte quadrado, a conversão para WebP e os tamanhos são feitos pelo Hugo no build.
- Para ajustar o enquadramento, use `foto_posicao` no YAML (`Center`, `Top`, `Smart` etc.).
- Fotos de pessoas devem ser publicadas com autorização.
