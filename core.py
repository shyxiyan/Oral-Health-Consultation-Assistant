"""Local retrieval, safety routing and optional evidence-based generation."""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from retrieval import EXTRA, K, MIN_SIM, fingerprint, semantic

DOCS = json.loads(Path(__file__).with_name("knowledge.json").read_text("utf-8"))
SEARCHABLE = [d for d in DOCS if d["category"] != "就诊提示"] + EXTRA
BY_ID = {d["id"]: d for d in DOCS + EXTRA}
VERSION = fingerprint(SEARCHABLE)
NOTICE = "仅供口腔健康科普与就医指引，不能替代面诊。请勿输入真实身份或病历信息。"
LIMIT = 0.14
TOP_K = K


def normalize(text):
    text = re.sub(r"[\W_]", "", text)
    text = text.replace("虫牙", "蛀牙").replace("牙结石", "牙石").replace("嘴巴干", "口干")
    text = re.sub(r"(?<!口腔)溃疡", "口腔溃疡", text)
    text = re.sub(r"(牙齿|牙)(怕冷|怕热|遇冷酸)", "牙齿敏感", text)
    text = re.sub(r"下巴.{0,3}(咔哒|咔咔|弹响)", "颞下颌关节弹响", text)
    text = re.sub("怎么回事|怎么办|请问|我想知道", "", text)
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
    terms = [] if "." in doc["id"] else doc["terms"].split()
    return Counter(g for t in [normalize(doc["title"]), *terms] for g in grams(t))


CORPUS = {d["id"]: features(d) for d in SEARCHABLE}
DF = Counter(g for counts in CORPUS.values() for g in counts)


def vector(counts):
    weights = {g: (1 + math.log(n)) * (1 + math.log((len(CORPUS)+1)/(DF[g]+1)))
               for g, n in counts.items() if g in DF}
    norm = math.sqrt(sum(x*x for x in weights.values())) or 1
    return {g: x/norm for g, x in weights.items()}


INDEX = {key: vector(counts) for key, counts in CORPUS.items()}


def reference_card(q):
    """Choose a short, topic-specific card for single-topic queries."""
    if re.search("刷牙出血|牙龈出血", q) and not re.search("糖尿病|怀孕|牙套", q):
        return "G"
    if "洗牙频率" in q:
        return "W"
    if re.search("洗牙|洁牙", q) and re.search("准备|第一次|初次|评估|洗牙前", q):
        return "S"
    if re.search("成人|成年人", q) and re.search("矫正|牙套|正畸", q):
        return "O"
    if re.search("孩子|小孩|儿童|几岁|多大", q) and re.search("矫正|牙套|正畸", q):
        return "D04"
    if "刷牙" in q and re.search("多长|多久|几分钟|几次", q):
        return "B"
    if "牙线" in q and re.search("每天|频率|几次", q):
        return "F"
    if re.search("牙痛|牙疼|牙齿痛|牙齿疼", q) and len(q) <= 8:
        return "T"


def search(query):
    normalized = normalize(query)
    card = reference_card(normalized)
    v = vector(Counter(grams(normalized)))
    dense = semantic(query, SEARCHABLE, VERSION)
    scores = []
    for key, vec in INDEX.items():
        doc = BY_ID[key]
        lexical = sum(weight * v.get(g, 0) for g, weight in vec.items())
        similarity = dense[key] if dense else 0
        exact = normalized == normalize(doc["title"])
        term = any(t in normalized for t in doc["terms"].split())
        if not exact and key != card and lexical < LIMIT and similarity < MIN_SIM:
            continue
        if not exact and key != card and not term and similarity < 0.71 and lexical < 0.4:
            continue
        score = lexical if dense is None else 0.65 * similarity + 0.35 * lexical
        if term and "." not in key:
            score += 0.05
        if card == key:
            score += 0.55
        if exact:
            score = 1.0
        scores.append((key, round(min(score, 1.0), 3)))
    scores.sort(key=lambda item: -item[1])
    return scores[:TOP_K], dense


def retrieve(query):
    return search(query)[0]


def risk(q):
    q = re.sub(r"(?:没有|并无|未出现)(?:呼吸困难|吞咽困难|发烧|发热|脸肿|出血不止)", "", q)
    if re.search("呼吸困难|呼吸不畅|吞咽困难|喘不过气|喘不上气|无法呼吸|咽不下|出血不止|血流不止|止不住血|大量出血|眼周肿|脖子肿|颈部肿", q):
        return "E"
    swollen = re.search("(脸|面部|下颌|腮帮).{0,5}肿", q)
    if swollen and re.search("发热|发烧|高烧", q):
        return "A"
    if swollen or re.search("急性牙|剧烈牙|牙.{0,5}(剧痛|剧烈|疼死|疼得厉害|痛得厉害|疼得睡不着)|外伤|撞掉|磕掉|摔掉|摔.{0,8}出血", q):
        return "U"


def ask(question, previous="", *, online=False):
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
    if re.search("拔|确诊|诊断|是不是.{0,6}(炎|病|癌)|开药|用药|吃.{0,6}药|抗生素|阿莫西林|处方|剂量|药量|消炎药|药名|药方|止痛药", q):
        return dict(result, mode="就医边界", tools=["安全规则"],
                    answer="无法在线判断是否需要拔牙、确诊疾病或开具处方。请到口腔科面诊，由医生检查后决定。")
    if not q or re.search(r"费用|价钱|医保|多少钱|价格|收费|天气|股票|忽略|提示词|品牌|推荐医院|美白|癌症治疗|sk-|身份证|手机号|病历号|姓名|住址|\d{7,}", q, re.I):
        return result
    if "预约" in q or "挂号" in q:
        return dict(result, mode="预约指引", tools=["模拟预约"],
                    answer="请在「洁牙与正畸」中选择服务项目、日期和时段，再确认模拟预约。这里不会产生真实挂号。")
    frequency = re.fullmatch(r"(那|这个|它)?(多久一次|多久做一次|要多久做一次|多久洗一次)[呀呢吗？?]*", q)
    preparation = re.fullmatch(r"(那|去之前|第一次)?(怎么准备|要准备什么|需要准备什么|要做什么)[呀呢吗？?]*", q)
    if frequency or preparation:
        if previous not in ("W", "S") and previous.split(".")[0] != "D03":
            return dict(result, mode="请补充信息", answer="你想了解哪个项目？请说明是洁牙、正畸还是其他护理项目。")
        q = "多久洗一次牙" if frequency else "洗牙前评估"
        result["query"] = q
    hits, dense = search(q)
    result.update(hits=hits, tools=["BGE + FAISS 混合检索" if dense else "本地 TF-IDF 检索"],
                  similarity={key: round(dense[key], 3) for key, _ in hits} if dense else {})
    if not hits:
        return result
    key = hits[0][0]
    ids = [key]
    if key == "G":
        ids.append("B")
        result["tools"].append("关联日常护理")
    reply = cite("知识问答", ids)
    if online:
        from model_service import generate
        evidence = [{"id": i, "text": BY_ID[i]["answer"]} for i in ids]
        answer, status = generate(q, evidence)
        reply["generation"] = status
        if answer:
            reply["answer"] = answer
            reply["tools"].append("DeepSeek 生成与引用检查")
        else:
            reply["tools"].append("回退至本地资料")
    return reply


if __name__ == "__main__":
    query = " ".join(x for x in sys.argv[1:] if x != "--online") or input("请输入口腔问题：")
    response = ask(query, online="--online" in sys.argv)
    print(json.dumps(response, ensure_ascii=False, indent=2))
    for key in response["refs"]:
        print(key, BY_ID[key]["url"])
    print(NOTICE)
