from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "ClaimLens_recording_narration.docx"


def set_run_font(run, size: int = 11, bold: bool = False, color: RGBColor | None = None) -> None:
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color


def add_paragraph(doc: Document, text: str, first_line: bool = True) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.line_spacing = 1.25
    paragraph.paragraph_format.space_after = Pt(7)
    if first_line:
        paragraph.paragraph_format.first_line_indent = Inches(0.24)
    run = paragraph.add_run(text)
    set_run_font(run)


def add_bullet(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(4)
    run = paragraph.add_run(text)
    set_run_font(run)


def build_doc() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(7)

    for style_name, size, color in [
        ("Heading 1", 16, RGBColor(12, 107, 88)),
        ("Heading 2", 13, RGBColor(31, 77, 70)),
    ]:
        style = styles[style_name]
        style.font.name = "Microsoft YaHei"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(10)
        style.paragraph_format.space_after = Pt(6)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title.add_run("ClaimLens 系统展示口述稿")
    set_run_font(title_run, size=20, bold=True, color=RGBColor(12, 107, 88))

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle_run = subtitle.add_run("录屏讲解版：按照系统执行流程介绍功能与设计亮点")
    set_run_font(subtitle_run, size=10, color=RGBColor(90, 105, 101))

    divider = doc.add_paragraph()
    p_format = divider._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "D9E4E0")
    borders.append(bottom)
    p_format.append(borders)

    note = doc.add_paragraph()
    note.paragraph_format.left_indent = Inches(0.15)
    note.paragraph_format.right_indent = Inches(0.15)
    note.paragraph_format.space_after = Pt(12)
    note_run = note.add_run("使用建议：录屏时可以直接按以下段落顺序讲解，语速正常约 5 到 7 分钟。")
    set_run_font(note_run, bold=True, color=RGBColor(31, 77, 70))

    paragraphs = [
        "大家好，我展示的项目叫 ClaimLens，是一个多源信息核验与证据组织系统。它面向的场景是：当我们看到一段由大模型生成的技术描述、调研结论、新闻表述或商业分析时，不能只看它说得是否流畅，而要进一步判断里面的关键说法是否准确、依据是否充分、有没有遗漏或误导。ClaimLens 的核心思路就是把一段文本拆成多个可以单独核验的断言，再围绕每条断言检索证据、评估证据质量，最后生成带引用的中文核验报告。",
        "接下来我按照系统执行流程来展示。左侧是输入区，可以直接粘贴待核验文本，也可以导入本地文本文件，还可以填写来源 URL。对于 URL，后端会尝试抓取网页正文，把网页内容并入待核验文本。这里我使用示例文本，里面故意放了几种不同类型的说法：有 AI 技术发展的描述，有论文和模型相关描述，也有一些可能过度泛化或者缺少来源的说法。这样可以展示系统不仅能判断明显正确或明显错误的句子，也能处理证据不足和部分支持的情况。",
        "点击开始核验以后，左下角可以看到 Agent 执行轨迹。这个轨迹现在是由后端通过 SSE，也就是 Server-Sent Events，实时推送给前端的。也就是说，前端不是等后端全部处理完再一次性显示，而是后端每完成一个阶段就推送一条步骤信息。这个设计可以让用户看到系统正在经历理解输入、调用增强模型、抽取断言、生成检索式、检索证据、评估证据和生成报告这些阶段。如果核验过程比较慢，也可以点击停止核验，中断当前前端请求。",
        "第一步是理解输入。系统会读取用户文本、URL 或上传文件中的内容，并统一整理成后续流水线可以处理的格式。这里的目标不是马上下结论，而是先把输入变成可以分析的核验对象。",
        "第二步是千问增强。项目里接入了千问 API，它的作用不是直接替系统编一个真假答案，而是辅助做两个更适合大模型的任务：一是帮助抽取更自然的断言，尤其是中文和英文混合、句子结构比较复杂的输入；二是辅助生成更好的检索式和证据立场判断。为了避免大模型把原始说法改弱，系统还加了保护规则：如果千问抽取断言时漏掉了原文里的关键限定词，比如机构名、模型名、数字、否定词，系统会回退到规则抽取的原句。这样可以避免核验对象被悄悄改写。",
        "第三步是抽取关键断言。系统不会对整段文本只给一个总分，而是把它拆成断言级别。例如一段话里同时说 Transformer 的来源、BERT 的发布方、RAG 的作用、某模型超过 GPT-4，以及被医院用于临床诊断，这些会被拆成不同断言分别判断。这样做的好处是更精细：一段话里可能有些说法是可信的，有些是错误的，有些则是证据不足的。",
        "第四步是生成检索式。这里系统会同时生成中文和英文检索式。这个环节很重要，因为很多技术类事实用中文原句搜索不一定能找到好证据。比如用户输入 CNN、RNN、Transformer 这类中英文混合句子，系统会通过 tokenizer 和千问生成英文关键词、技术术语、对比关系、历史发展线索等 query。这样可以提高召回率。",
        "第五步是多源检索证据。这里我接入了 Brave Search API，它是当前系统的正式 Web Search 来源，用来搜索公开网页。除此之外，系统还保留了 DuckDuckGo HTML 作为无 key fallback，并接入了 OpenAlex、Semantic Scholar、arXiv 和 Wikipedia 等来源。OpenAlex、Semantic Scholar 和 arXiv 更偏学术论文，Wikipedia 和 Brave Search 更适合通用概念和公开网页。系统还内置了基础 AI 概念证据库，比如 Transformer、BERT、RAG、CNN、RNN 等常见概念，避免一些基础事实因为搜索接口临时召回失败就完全无法判断。",
        "检索到候选来源以后，document fetcher 会尝试抓取网页正文，并从网页中切分出与断言更相关的片段。这样系统不是只拿搜索结果标题做判断，而是尽量获取正文证据。对于 PDF 或 Office 文件，目前系统会明确提示暂未启用完整解析，而不会假装已经支持。",
        "第六步是证据过滤和排序。系统会计算证据和断言之间的相关性，检查核心实体是否匹配。比如断言里提到 BERT、Google、Transformer，证据里如果只提到 BERT 但没有覆盖 Google 或 Transformer，就不能轻易算作完全支持。再比如断言里提到 CNN 和 RNN 的关系，系统会识别 CNN、convolutional neural network、RNN、recurrent neural network 这些同义表达，避免因为中文和英文混合导致匹配失败。",
        "第七步是证据立场判断。每条证据会被分为支持、反驳、部分支持或证据不足。这里既有规则判断，也有千问辅助判断。规则部分负责兜底和加护栏，千问负责理解证据片段和断言之间更复杂的语义关系。比如一个证据只说明 RAG 可以结合检索增强生成，但同时也指出检索材料质量会影响回答，那它可能是部分支持，而不是简单的完全支持。",
        "第八步是评分。系统的评分不是单纯看有没有搜到网页，而是综合来源质量、相关性、时效性和证据立场。来源质量会考虑来源是否权威，比如论文、官方文档、知名教材、学术数据库通常分数更高；相关性会看证据是否覆盖断言的核心实体、指标或关系；时效性会看发布时间是否适合当前问题；立场冲突则会影响最终结论。如果高质量证据反驳了断言的关键部分，系统会倾向于给出可能错误；如果有多条高质量证据支持且没有明显反驳，才会给出可信或基本可信。",
        "在界面中间，每条断言都有独立的结论和置信度。点击断言以后，可以看到右侧的证据详情。这里有一个证据冲突概览，用颜色和数量展示支持、反驳、部分支持和信息不足证据的分布。下面的证据卡片也按三栏组织：支持证据、反驳与限制、信息不足。每张卡片都会显示来源、发布时间、证据摘录、来源质量、相关性、时效性，以及质量解释。这样用户不仅知道系统给了什么结论，也能看到结论为什么成立。",
        "右侧是自动生成的中文 Markdown 核验报告。报告不是纯文本展示，而是已经渲染成文档格式。它包含摘要、断言数量、平均置信度、结论分布、每条断言的结论解释、检索式、分组证据和来源列表。每条证据都有类似 S1、S2 的引用编号，报告末尾会列出对应的来源链接。这个设计是为了让核验结果可以被复查，而不是停留在一个不可追溯的回答。",
        "系统还提供了用户反馈按钮，比如有帮助和不准确。用户反馈会记录到后端的反馈文件中，后续可以用来分析哪些类型的断言容易误判，从而优化检索策略、提示词、证据排序和评分规则。这对应任务中提到的用户反馈驱动的核验策略优化。",
        "最后总结一下项目亮点。第一，系统是断言级核验，而不是整段文本一刀切。第二，它接入了 Brave Search、OpenAlex、Semantic Scholar、arXiv、Wikipedia、网页正文抓取和千问增强，形成多源证据检索链路。第三，它对证据做了结构化评估，包括来源质量、时效性、相关性和支持或反驳立场。第四，前端提供证据冲突可视化和证据分栏，能直观看到不同来源之间的关系。第五，系统最终生成带引用的中文 Markdown 报告，适合保存、复查和展示。整体来看，ClaimLens 不是一个简单聊天问答应用，而是一个围绕断言抽取、证据检索、证据评估、可解释结论和报告生成构建的信息核验工作流。",
    ]
    for text in paragraphs:
        add_paragraph(doc, text)

    heading = doc.add_paragraph()
    heading.style = styles["Heading 1"]
    heading.add_run("录屏时建议重点停留的界面")

    for item in [
        "左侧输入区：展示文本输入、导入文件和 URL 输入。",
        "Agent 执行轨迹：强调 SSE 实时推送和可停止核验。",
        "断言列表：展示同一段文本被拆成多个断言分别评分。",
        "证据详情：展示支持、反驳与限制、信息不足三栏。",
        "证据冲突概览：展示不同立场证据的数量分布。",
        "中文 Markdown 报告：展示引用编号和来源列表。",
    ]:
        add_bullet(doc, item)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run("ClaimLens 系统展示讲稿")
    set_run_font(footer_run, size=9, color=RGBColor(120, 130, 126))

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build_doc()
