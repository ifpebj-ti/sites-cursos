#!/usr/bin/env python3
"""Gera o modelo editável do termo de consentimento de discentes em DOCX.

O texto segue a estrutura da *Declaração de Autorização de Uso de Imagem e Voz
para fins institucionais* do IFPE (portal.ifpe.edu.br/imprensa/termos-de-cessao-de-imagem),
adaptada para a publicação de dados no portal do curso.

Os rótulos são exatamente os que ``scripts/processar_termos.py`` reconhece, para
que o documento preenchido seja lido automaticamente. Cada rótulo fica em um
parágrafo próprio, com o valor na mesma linha.
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

try:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Instale python-docx: pip install -r scripts/requirements.txt"
    ) from exc

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "termos" / "modelo"

INSTITUICAO = "INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DE PERNAMBUCO"
CAMPUS = "Campus Belo Jardim · Coordenação dos Cursos Superiores de Tecnologia da Informação"

VERDE = RGBColor(0x0B, 0x6B, 0x3A)
CINZA = RGBColor(0x44, 0x4B, 0x45)

# As linhas precisam caber ao lado do rótulo: o extrator lê rótulo e valor na
# mesma linha, e a quebra visual não pode empurrar o valor para baixo.
LINHA = "_" * 38
LINHA_CURTA = "_" * 18
LINHA_AUTORIZACAO = "_" * 14


def versao_vigente() -> str:
    """Lê a versão do termo cadastrada no site, para o modelo nunca divergir."""
    path = ROOT / "sites" / "ads" / "data" / "consentimentos.yaml"
    if not path.exists():
        return "AAAA-MM-DD"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return str(data.get("versao") or "AAAA-MM-DD")


def titulo(document: Document, texto: str, subtitulo: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(8)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(texto)
    run.bold = True
    run.font.size = Pt(12.5)
    run.font.name = "Arial"
    run.font.color.rgb = VERDE

    legenda = document.add_paragraph()
    legenda.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legenda.paragraph_format.space_after = Pt(12)
    legenda.paragraph_format.keep_with_next = True
    run = legenda.add_run(subtitulo)
    run.font.size = Pt(9.5)
    run.font.name = "Arial"
    run.font.color.rgb = CINZA


def secao(document: Document, numero: str, texto: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(14)
    paragraph.paragraph_format.space_after = Pt(6)
    run = paragraph.add_run(f"{numero}. {texto.upper()}")
    run.bold = True
    run.font.size = Pt(10)
    run.font.name = "Arial"
    run.font.color.rgb = VERDE
    paragraph.paragraph_format.keep_with_next = True


def corpo(document: Document, texto: str, *, justificado: bool = True) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justificado else WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = 1.15
    run = paragraph.add_run(texto)
    run.font.size = Pt(10.5)
    run.font.name = "Arial"


def marcador(document: Document, texto: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.left_indent = Cm(0.8)
    paragraph.paragraph_format.first_line_indent = Cm(-0.4)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.1
    run = paragraph.add_run("•\t" + texto)
    run.font.size = Pt(10.5)
    run.font.name = "Arial"


def campo(document: Document, rotulo: str, linha: str = LINHA, *, negrito: bool = True) -> None:
    """Parágrafo ``Rótulo: ____`` — o extrator lê valor e rótulo na mesma linha."""
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(8)
    label = paragraph.add_run(f"{rotulo}: ")
    label.bold = negrito
    label.font.size = Pt(10.5)
    label.font.name = "Arial"
    value = paragraph.add_run(linha)
    value.font.size = Pt(10.5)
    value.font.name = "Arial"
    value.font.color.rgb = CINZA


def nota(document: Document, texto: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(12)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = paragraph.add_run(texto)
    run.italic = True
    run.font.size = Pt(8.5)
    run.font.name = "Arial"
    run.font.color.rgb = CINZA


def regua(document: Document) -> None:
    """Linha horizontal via borda de parágrafo (não depende de caracteres)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(2)
    pPr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "0B6B3A")
    borders.append(bottom)
    pPr.append(borders)


def cabecalho(document: Document, subtitulo: str) -> None:
    section = document.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run(INSTITUICAO)
    run.bold = True
    run.font.size = Pt(9.5)
    run.font.name = "Arial"

    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(2)
    run = paragraph.add_run(CAMPUS)
    run.font.size = Pt(8.5)
    run.font.name = "Arial"
    run.font.color.rgb = CINZA

    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run(subtitulo)
    run.font.size = Pt(8.5)
    run.font.name = "Arial"
    run.font.color.rgb = CINZA

    regua(document)


def assinatura(document: Document, rotulo: str, email: str, telefone: str) -> None:
    secao(document, "6", "Assinatura")
    corpo(
        document,
        "Por ser expressão da verdade, firmo a presente declaração, ciente de que a "
        "publicação ocorrerá somente após o registro deste termo pela coordenação do curso.",
    )
    campo(document, "Local e data", "_" * 24 + " , " + "_" * 16, negrito=True)
    document.add_paragraph()
    linha = document.add_paragraph()
    linha.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = linha.add_run("_" * 62)
    run.font.size = Pt(10.5)
    legenda = document.add_paragraph()
    legenda.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = legenda.add_run(rotulo)
    run.font.size = Pt(9)
    run.font.name = "Arial"
    run.font.color.rgb = CINZA
    campo(document, email, LINHA)
    campo(document, telefone, LINHA)


def declaracoes(document: Document, menor: bool) -> None:
    secao(document, "4", "Declaração de ciência")
    corpo(document, "Declaro estar ciente de que:")
    marcador(
        document,
        "não haverá qualquer tipo de remuneração ou compensação financeira pela "
        "publicação dos dados;",
    )
    marcador(
        document,
        "o tratamento observa a Lei Geral de Proteção de Dados Pessoais (LGPD — Lei nº "
        "13.709/2018), a Lei de Acesso à Informação (LAI — Lei nº 12.527/2011) e a "
        "Política de Comunicação do IFPE"
        + (", bem como o Estatuto da Criança e do Adolescente (ECA — Lei nº 8.069/1990)" if menor else "")
        + ";",
    )
    marcador(
        document,
        "o IFPE utilizará os dados de forma ética, respeitosa e compatível com a "
        "finalidade acadêmica, resguardando a dignidade, a integridade e os direitos do "
        "titular;",
    )
    marcador(
        document,
        "posso solicitar a confirmação, o acesso, a correção, a anonimização ou a "
        "eliminação dos dados publicados, nos termos do art. 18 da LGPD;",
    )
    marcador(
        document,
        "posso revogar este consentimento a qualquer tempo, mediante solicitação à "
        "coordenação do curso, resguardadas as publicações já realizadas até a data da "
        "revogação;",
    )
    marcador(
        document,
        "a recusa ou a revogação não gera qualquer prejuízo acadêmico, pedagógico ou "
        "administrativo.",
    )


def identificacao(document: Document, menor: bool) -> None:
    secao(document, "1", "Identificação")
    campo(document, "Nome completo")
    campo(document, "Curso")
    campo(document, "Turma")
    if menor:
        campo(document, "Data de nascimento", LINHA_CURTA, negrito=True)
        campo(document, "Nome do(a) responsável legal")
        campo(document, "CPF do(a) responsável legal", LINHA_CURTA, negrito=True)
    else:
        campo(document, "CPF", LINHA_CURTA, negrito=True)
    campo(document, "Matrícula (uso interno da coordenação)", LINHA_CURTA, negrito=True)


def autorizacoes(document: Document) -> None:
    secao(document, "3", "Autorizações")
    corpo(
        document,
        "Preencha os três campos abaixo com SIM ou NÃO. As autorizações são independentes: "
        "é possível autorizar os dados acadêmicos e não autorizar a foto, por exemplo.",
    )
    campo(document, "Autorizo a publicação dos meus dados neste portal", LINHA_AUTORIZACAO)
    campo(document, "Autorizo a publicação da minha foto", LINHA_AUTORIZACAO)
    campo(document, "Autorizo a publicação de links acadêmicos/profissionais", LINHA_AUTORIZACAO)
    corpo(
        document,
        "A ausência de autorização, ou a marcação NÃO, não impede a publicação de "
        "informações agregadas do curso, que não identificam individualmente o estudante.",
    )


def dados_publicados(document: Document) -> None:
    secao(document, "2", "Dados que poderão ser publicados")
    corpo(document, "A autorização alcança exclusivamente os itens abaixo:")
    marcador(document, "nome completo e turma de ingresso;")
    marcador(document, "ano de ingresso e situação (em curso ou egresso);")
    marcador(document, "foto de perfil, quando expressamente autorizada;")
    marcador(document, "honrarias e premiações acadêmicas;")
    marcador(document, "links acadêmicos e profissionais (Lattes, ORCID e LinkedIn).")
    corpo(
        document,
        "Não são publicados, em nenhuma hipótese: CPF, matrícula, endereço, telefone, "
        "e-mail pessoal, notas, frequência ou qualquer dado sensível.",
    )


def registro(document: Document, versao: str) -> None:
    secao(document, "5", "Registro do consentimento")
    corpo(
        document,
        "Preenchimento exclusivo da coordenação, no momento do recebimento do termo.",
    )
    campo(document, "Versão do termo", versao)
    campo(document, "Data", "__/__/____", negrito=True)
    campo(document, "Protocolo")


def preambulo(document: Document, menor: bool) -> None:
    if menor:
        corpo(
            document,
            "Eu, na qualidade de responsável legal pelo(a) estudante identificado(a) neste "
            "termo, vinculado(a) ao Instituto Federal de Educação, Ciência e Tecnologia de "
            "Pernambuco (IFPE), Campus Belo Jardim, AUTORIZO, de forma livre, informada e "
            "inequívoca, a publicação dos dados pessoais do(a) estudante no portal "
            "institucional do curso, nos termos e limites aqui descritos.",
        )
        return
    corpo(
        document,
        "Eu, estudante identificado(a) neste termo, vinculado(a) ao Instituto Federal de "
        "Educação, Ciência e Tecnologia de Pernambuco (IFPE), Campus Belo Jardim, AUTORIZO, "
        "de forma livre, informada e inequívoca, a publicação dos meus dados pessoais no "
        "portal institucional do curso, nos termos e limites aqui descritos.",
    )


def rodape_modelo(document: Document) -> None:
    nota(
        document,
        "Modelo baseado na Declaração de Autorização de Uso de Imagem e Voz para fins "
        "institucionais do IFPE (portal.ifpe.edu.br/imprensa/termos-de-cessao-de-imagem) e "
        "na Lei nº 13.709/2018 (LGPD). Este documento é uma minuta: deve ser validado pelo "
        "Encarregado de Tratamento de Dados Pessoais e pelo jurídico do IFPE antes de ser "
        "usado como instrumento oficial.",
    )


def gerar(menor: bool) -> Path:
    versao = versao_vigente()
    document = Document()
    document.core_properties.title = "Termo de consentimento para publicação de dados de discente"
    document.core_properties.author = "Coordenação dos Cursos Superiores de TI — IFPE Campus Belo Jardim"

    cabecalho(
        document,
        "Portal dos cursos · Análise e Desenvolvimento de Sistemas e Engenharia de Software",
    )
    titulo(
        document,
        "TERMO DE CONSENTIMENTO PARA PUBLICAÇÃO DE DADOS PESSOAIS",
        (
            "Portal do curso · estudante menor de 18 anos, com assinatura do(a) responsável legal"
            if menor
            else "Portal do curso · estudante maior de 18 anos"
        ),
    )
    preambulo(document, menor)
    identificacao(document, menor)
    dados_publicados(document)
    autorizacoes(document)
    declaracoes(document, menor)
    registro(document, versao)
    assinatura(
        document,
        "Assinatura do(a) responsável legal" if menor else "Assinatura do(a) estudante",
        "E-mail do(a) responsável legal" if menor else "E-mail",
        "Telefone do(a) responsável legal" if menor else "Telefone",
    )
    rodape_modelo(document)

    nome = (
        "modelo-termo-consentimento-responsavel.docx"
        if menor
        else "modelo-termo-consentimento-discente.docx"
    )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    destino = OUTPUT / nome
    document.save(destino)
    return destino


def publicar(arquivos: list[Path]) -> list[Path]:
    """Copia os modelos para o download público de cada site."""
    copiados: list[Path] = []
    for site in ("ads", "engenharia-de-software"):
        destino_dir = ROOT / "sites" / site / "static" / "documentos"
        destino_dir.mkdir(parents=True, exist_ok=True)
        for arquivo in arquivos:
            for extra in (arquivo, arquivo.with_suffix(".odt")):
                if not extra.exists():
                    continue
                destino = destino_dir / extra.name
                destino.write_bytes(extra.read_bytes())
                copiados.append(destino)
    return copiados


def main() -> int:
    gerados = [gerar(False), gerar(True)]
    for path in gerados:
        print(f"Gerado: {path.relative_to(ROOT)}")
    # Os ODT são convertidos à parte; publica o que existir.
    publicados = publicar(gerados)
    for path in publicados:
        print(f"Publicado: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
