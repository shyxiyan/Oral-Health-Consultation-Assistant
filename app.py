"""齿护 AI · local retrieval with opt-in generation."""
from datetime import date, timedelta
from pathlib import Path
from base64 import b64encode

import streamlit as st
from core import DOCS, BY_ID, LIMIT, TOP_K, NOTICE, ask
from retrieval import ARTICLES, MIN_SIM
from model_service import api_key

st.set_page_config(page_title="齿护 AI · 口腔健康咨询", page_icon="🦷", layout="wide")
st.html(Path(__file__).with_name("style.html").read_text("utf-8"))
state = st.session_state
PAGES = ["智能咨询", "症状评估", "洁牙与正畸", "护理知识库"]
for name, default in dict(page=PAGES[0], history=[[]], active=0, appointments=[]).items():
    state.setdefault(name, default)


def go(page):
    state.page = page


def activate(index=None):
    if index is None:
        state.history.insert(0, [])
        index = 0
    state.active = index
    go(PAGES[0])


def queue(question):
    state.pending = question
    go(PAGES[0])


def source(key):
    doc = BY_ID[key]
    st.markdown(f"[{key} · {doc['source']}]({doc['url']})")


def render(result):
    if result["mode"] in ("紧急就医", "尽快就诊"):
        st.error(result["answer"])
    elif result["mode"] in ("就医边界", "资料不足"):
        st.warning(result["answer"])
    else:
        st.write(result["answer"])
    if result.get("generation"):
        if "DeepSeek 生成与引用检查" in result["tools"]:
            st.caption("DeepSeek 生成 · 引用编号已核对")
        else:
            st.caption(result["generation"] + "，已显示本地资料。")
    for key in result["refs"]:
        source(key)
    with st.expander("查看检索与处理过程"):
        st.write("处理方式 · " + result["mode"])
        st.caption(" → ".join(result["tools"]) or "范围检查")
        if "similarity" in result:
            st.text("检索词 · " + result["query"])
            st.caption(f"前 {TOP_K} 条候选 · 字词阈值 {LIMIT} · 主题和常见问法参与排序")
            if result["similarity"]:
                st.caption(f"语义候选阈值 {MIN_SIM} · 排序分包括字词、语义和规则加分")
            if not result["hits"]:
                st.write("无达标片段")
            for key, score in result["hits"]:
                doc = BY_ID[key]
                st.markdown(f"**{key} · {doc['title']}**　排序分 {score:.3f}")
                if key in result["similarity"]:
                    st.caption(f"语义余弦相似度 {result['similarity'][key]:.3f}")
                st.caption(doc["answer"])
    st.caption(NOTICE)


with st.sidebar:
    st.markdown('<div class="logo"><b>✚</b> 齿护 <span>AI</span></div>', unsafe_allow_html=True)
    st.caption("口腔健康咨询助手")
    st.button("新建对话", icon=":material/add:", on_click=activate, width="stretch")
    st.divider()
    for page, icon in zip(PAGES, ["forum", "fact_check", "calendar_month", "menu_book"]):
        st.button(page, icon=f":material/{icon}:", key="nav"+page, width="stretch",
                  type="primary" if state.page == page else "tertiary", on_click=go, args=(page,))
    st.divider()
    st.caption("最近对话 · 仅当前会话")
    for i, history in enumerate(state.history):
        if history:
            st.button(history[0][0][:16], key=f"hist{i}", on_click=activate,
                      args=(i,), type="tertiary", icon=":material/chat_bubble_outline:")
    if not any(state.history):
        st.caption("提问后可在这里回看")
    st.divider()
    configured = bool(api_key())
    online = st.toggle("DeepSeek 联网回答", value=False, disabled=not configured)
    st.caption("仅向 DeepSeek 发送本次问题和引用摘要。请使用虚构问题。" if online
               else "本地检索 · 离线摘录" if configured else "本地检索 · 尚未配置 DeepSeek")


def chat():
    messages = state.history[state.active]
    q = state.pop("pending", "")
    if q:
        ids = messages[-1][1]["refs"] if messages else []
        with st.spinner("正在查找资料…"):
            reply = ask(q, ids[0] if ids else "", online=online)
        messages.append((q, reply))
    if not messages:
        icon = b64encode(Path(__file__).with_name("tooth.svg").read_bytes()).decode()
        st.html(f"""<div class="hero">
        <img alt="" src="data:image/svg+xml;base64,{icon}">
        <div class="eyebrow">齿护 AI　 /　口腔健康咨询</div>
        <h1>今天想了解什么？</h1>
        <p>从一个具体问题开始，查看护理建议和原文出处。</p>
        
        </div>""")
        st.subheader("常见咨询")
        samples = [("最近刷牙老出血，是怎么回事？", "water_drop"),
                   ("多久洗一次牙合适？", "calendar_today"),
                   ("成年人还可以戴牙套吗？", "sentiment_satisfied"),
                   ("每天刷牙多长时间？", "schedule")]
        cols = st.columns(2)
        for i, (prompt, icon) in enumerate(samples):
            cols[i % 2].button(prompt, on_click=queue, args=(prompt,),
                               width="stretch", icon=f":material/{icon}:")
        st.caption(NOTICE)
    else:
        st.subheader("智能咨询")
        for i, (question, result) in enumerate(messages):
            with st.chat_message("user"):
                st.text(question)
            with st.chat_message("assistant", avatar="🦷"):
                render(result)
                if result["mode"] == "预约指引":
                    st.button("进入模拟预约", key=f"book{i}", on_click=go, args=(PAGES[2],))
    if prompt := st.chat_input("输入口腔健康问题，例如「牙线每天用吗？」", max_chars=400):
        if prompt.strip():
            queue(prompt.strip())
            st.rerun()


def assess():
    st.title("症状评估")
    st.write("选择符合当前情况的描述，查看就医提示。仅演示有限的规则，不能排除急症。")
    with st.form("assessment"):
        main = st.radio("主要困扰", ["刷牙出血", "牙痛", "剧烈牙痛", "口腔外伤", "脸肿", "其他"])
        flags = st.multiselect("伴随情况（可多选）", ["发热", "出血不止", "吞咽困难", "呼吸困难"])
        submit = st.form_submit_button("查看就诊建议", type="primary")
    if submit:
        render(ask(main+"，"+"，".join(flags)))


def services():
    st.title("洁牙与正畸")
    for col, key in zip(st.columns(2), ("S", "O")):
        with col.container(border=True):
            st.subheader(BY_ID[key]["title"])
            st.write(BY_ID[key]["answer"])
            source(key)
    st.subheader("模拟预约")
    st.info("课堂演示数据 · 不连接医院，不产生真实挂号。请勿用于急症。")
    service = st.radio("预约项目", ["洁牙咨询", "正畸咨询"], horizontal=True)
    day = st.date_input("预约日期", min_value=date.today(), max_value=date.today()+timedelta(days=30))
    times = ["09:00", "10:30", "14:00", "15:30"]
    free = [t for t in times if (service, day, t) not in state.appointments]
    slot = st.radio("可选时段", free, horizontal=True) if free else None
    if slot:
        st.write(f"请核对　{service}　{day}　{slot}")
        if st.button("确认模拟预约", type="primary"):
            state.appointments.append((service, day, slot))
            state.booked = True
            st.rerun()
    else:
        st.warning("当前日期没有可用时段，请切换日期。")
    if state.pop("booked", False):
        st.success("模拟预约成功，仅保存在当前会话。")
    for i, (name, d, t) in enumerate(state.appointments):
        left, right = st.columns([4, 1])
        left.write(f"演示记录　{name}　{d}　{t}")
        if right.button("取消", key=f"cancel{i}"):
            state.appointments.pop(i)
            st.rerun()


def library():
    st.title("护理知识库")
    category = st.radio("按主题浏览", ["全部", "日常护理", "常见问题", "洁牙正畸", "就诊提示", "健康政策"], horizontal=True)
    keyword = st.text_input("搜索资料", placeholder="输入关键词，如牙线、正畸")
    def matches(doc):
        fields = [doc["title"], doc["terms"], doc.get("answer", ""), doc.get("summary", "")]
        for item in doc.get("faq", []):
            fields.extend([item["question"], item["answer"]])
        return category in ("全部", doc["category"]) and any(keyword.strip() in text for text in fields)

    docs = [d for d in DOCS + ARTICLES if matches(d)]
    st.caption(f"匹配 {len(docs)} 条 · 全库 {len(ARTICLES)} 篇资料、{sum(len(a['faq']) for a in ARTICLES)} 条问答")
    if len(docs) > 6:
        page = st.selectbox("页码", range(1, (len(docs)+5)//6+1))
        docs = docs[(page-1)*6:page*6]
    for doc in docs:
        with st.container(border=True):
            st.subheader(doc["title"])
            st.write(doc.get("summary", doc.get("answer")))
            if "faq" in doc:
                with st.expander(f"常见问答 · {len(doc['faq'])} 条"):
                    for pair in doc["faq"]:
                        st.markdown("**" + pair["question"] + "**")
                        st.write(pair["answer"])
            source(doc["id"])
            if doc["category"] != "就诊提示":
                st.button("在对话中查看", key=doc["id"], on_click=queue, args=(doc["title"],))


if state.page != PAGES[0]:
    st.caption(NOTICE)
[chat, assess, services, library][PAGES.index(state.page)]()
