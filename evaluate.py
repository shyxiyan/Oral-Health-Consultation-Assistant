"""Reproduce the day-two sample, including raw dense similarities."""
from pathlib import Path
import re

from core import BY_ID, ask
from retrieval import EXTRA, ARTICLES

CASES = [
    ("刷牙时牙龈总是流血怎么办", ["G", "D01", "D28"]),
    ("应该隔多久洗一次牙", ["W", "D03.2"]),
    ("成年人还可以做牙齿矫正吗", ["O", "D04"]),
    ("活动假牙晚上睡觉时需要摘吗", ["D15"]),
    ("刷牙要刷几分钟", ["B", "D05"]),
    ("晚上睡觉经常磨牙是什么原因", ["D13"]),
    ("孩子的磨牙什么时候可以窝沟封闭", ["D20"]),
    ("张嘴时下巴咔哒响是什么情况", ["D24"]),
    ("根管治疗一般需要就诊几次", ["D19"]),
    ("口干会有哪些危害", ["D30", "D09"]),
]


def sample():
    lines = ["# 第 2 天检索抽样记录", "",
             "每题独立检索，按预先列出的资料编号及其子片段核对前五项。仅统计检索命中，回答可用率须另行评审。", "",
             "| 问题 | 预期编号 | 首项 | 首项语义余弦 | 排序分 | 前五项命中 |",
             "| --- | --- | --- | --- | --- | --- |"]
    total = 0
    for question, expected in CASES:
        result = ask(question)
        if not result.get("similarity"):
            raise RuntimeError("语义索引未生效，请先运行 python retrieval.py")
        key, score = result["hits"][0]
        hit = any(k == e or k.startswith(e+".") for k, _ in result["hits"] for e in expected)
        total += int(hit)
        label = BY_ID[key]["title"]
        lines.append(f"| {question} | {' / '.join(expected)} | {key} {label} | "
                     f"{result['similarity'][key]:.3f} | {score:.3f} | {'是' if hit else '否'} |")
    lines.extend(["", f"本次抽样命中 {total}/{len(CASES)}。前五项按混合排序分选取。"
                  "该小样本用于课堂检查，独立验收集另建。"])
    Path(__file__).with_name("docs").joinpath("检索抽样.md").write_text("\n".join(lines)+"\n", "utf8")
    print("\n".join(lines))


def catalog():
    chars = sum(len(re.findall("[一-鿿]", d["answer"])) for d in EXTRA)
    lines = ["# 口腔知识库数据来源清单", "",
             f"共 {len(ARTICLES)} 个来源，{sum(len(a['faq']) for a in ARTICLES)} 条自建问答。"
             f"摘要与问答正文合计 {chars} 个汉字，排除标题、问句、标点和第一天的短卡。", "",
             "获取方式为公开网页。以机构发布或页面复核年份登记，中文摘要和问答由 DeepSeek 辅助整理，经初筛，尚待口腔专业人员复核。"
             "仅收录中文知识整理与出处，不收录网站图片、标志及整篇原文。", "",
             "NIDCR 资料按其[网站政策](https://www.nidcr.nih.gov/about-us/web-policies)逐项留意第三方例外。"
             "NHS 资料按[网站条款](https://www.nhs.uk/our-policies/terms-and-conditions/)标注机构和原文。"
             "中国卫生部门页面按公开资料作事实摘要，未取得额外转载授权。D32 为历史政策背景。", "",
             "| 编号 | 主题 | 发布机构与原文 | 年份 | FAQ |", "| --- | --- | --- | --- | --- |"]
    for a in ARTICLES:
        lines.append(f"| {a['id']} | {a['title']} | [{a['source']}]({a['url']}) | {a['year']} | {len(a['faq'])} |")
    Path(__file__).with_name("docs").joinpath("数据来源清单.md").write_text("\n".join(lines)+"\n", "utf8")


if __name__ == "__main__":
    catalog()
    sample()
