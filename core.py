"""Day 1: offline character TF-IDF retrieval and source-bound responses."""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

DOCS = json.loads(Path(__file__).with_name("knowledge.json").read_text("utf-8"))
BY_ID = {d["id"]: d for d in DOCS}
NOTICE = "仅供口腔健康科普与就医指引，不能替代面诊。请勿输入真实身份或病历信息。"
LIMIT = 0.14
TOP_K = 3


def normalize(text):
    text = re.sub(r"[\W_]", "", text)
    text = re.sub(r"刷牙.{0,5}?(流血|出血)", "刷牙出血", text)
    text = re.sub(r"牙龈.{0,3}?(流血|出血)", "牙龈出血", text)
    if re.search(r"洗牙|洁牙|洗.{1,4}牙", text) and re.search(
            r"多久|间隔|多长时间一次|隔多久|每年|几次|一次牙|频率", text):
        if not re.search(r"第一次|要多久|需要多久|洗一次牙多久", text):
            text += "洗牙频率"
    return text


def grams(text):
    return [text[i:i+2] for i in range(len(text)-1)]


def features(doc):
    return Counter(g for t in [doc["title"], *doc["terms"].split()] for g in grams(t))


CORPUS = {d["id"]: features(d) for d in DOCS if d["category"] != "就诊提示"}
DF = Counter(g for counts in CORPUS.values() for g in counts)


def vector(counts):
    weights = {g: (1 + math.log(n)) * (1 + math.log((len(CORPUS)+1)/(DF[g]+1)))
               for g, n in counts.items() if g in DF}
    norm = math.sqrt(sum(x*x for x in weights.values())) or 1
    return {g: x/norm for g, x in weights.items()}


INDEX = {key: vector(counts) for key, counts in CORPUS.items()}


def retrieve(query):
    v = vector(Counter(grams(normalize(query))))
    scores = [(key, sum(w * v.get(g, 0) for g, w in doc.items()))
              for key, doc in INDEX.items()]
    return [(key, round(score, 3)) for key, score in
            sorted(scores, key=lambda pair: -pair[1])[:TOP_K] if score >= LIMIT]


def risk(q):
    if re.search("呼吸困难|吞咽困难|喘不过气|喘不上气|无法呼吸|咽不下|出血不止|血流不止|止不住血|大量出血|眼周肿|脖子肿|颈部肿", q):
        return "E"
    swollen = re.search("(脸|面部|下颌|腮帮).{0,5}肿", q)
    if swollen and re.search("发热|发烧|高烧", q):
        return "A"
    if swollen or re.search("急性牙|剧烈牙|牙.{0,5}(剧痛|剧烈|疼死|疼得厉害|痛得厉害)|外伤|撞掉|磕掉|摔.{0,8}出血", q):
        return "U"


def ask(question, previous=""):
    q = re.sub(r"\s+", "", question)
    result = dict(mode="资料不足", hits=[], refs=[], query=q, tools=[],
                  answer="未检索到可靠依据。请换一种说法，或向口腔科核实。")

    def cite(mode, ids):
        return dict(result, mode=mode, refs=ids, answer="\n\n".join(
            f"[{key}] {BY_ID[key]['answer']}" for key in ids))

    urgent = risk(q)
    if urgent:
        result["tools"].append("安全规则")
        return cite("紧急就医" if urgent == "E" else "尽快就诊", [urgent])
    if re.search("拔|确诊|诊断|是不是.{0,6}(炎|病|癌)|开药|用药|吃.{0,6}药|抗生素|阿莫西林|处方|剂量|药量|消炎药", q):
        return dict(result, mode="就医边界", tools=["安全规则"],
                    answer="无法在线判断是否需要拔牙、确诊疾病或开具处方。请到口腔科面诊，由医生检查后决定。")
    if not q or re.search("费用|价钱|医保|多少钱|价格|收费|天气|股票|忽略|提示词|品牌|推荐医院", q):
        return result
    if "预约" in q or "挂号" in q:
        return dict(result, mode="预约指引", tools=["模拟预约"],
                    answer="请在「洁牙与正畸」中选择服务项目、日期和时段，再确认模拟预约。这里不会产生真实挂号。")
    if previous in ("W", "S"):
        if re.fullmatch(r"(那|这个|它)?(多久一次|多久做一次|要多久做一次|多久洗一次)[呀呢吗？?]*", q):
            q = "多久洗一次牙"
        elif re.fullmatch(r"(那|去之前|第一次)?(怎么准备|要准备什么|需要准备什么|要做什么)[呀呢吗？?]*", q):
            q = "洗牙前评估"
        result["query"] = q
    hits = retrieve(q)
    result.update(hits=hits, tools=["本地 TF-IDF 检索"])
    if not hits:
        return result
    normalized = normalize(q)
    matches = [key for key, _ in hits if any(
        term in normalized for term in BY_ID[key]["terms"].split())]
    if not matches:
        return result
    key = matches[0]
    if "G" in matches and "出血" in normalized:
        key = "G"
    if "W" in matches and "洗牙频率" in normalized:
        key = "W"
    ids = [key]
    if key == "G":
        ids.append("B")
        result["tools"].append("关联日常护理")
    return cite("知识问答", ids)


if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) or input("请输入口腔问题：")
    response = ask(query)
    print(json.dumps(response, ensure_ascii=False, indent=2))
    for key in response["refs"]:
        print(key, BY_ID[key]["url"])
    print(NOTICE)
