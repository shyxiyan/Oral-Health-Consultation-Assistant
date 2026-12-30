# 齿护 AI · 口腔健康咨询助手

医疗 AIGC 应用开发实训第 11 题。第 2 天版本支持 32 篇资料、103 条中文 FAQ、本地混合检索和可选的 DeepSeek 联网回答。请只用虚构问题。

## 第 2 天演示配置

1. Windows 使用 Python 3.12。首次双击 `setup_vector.bat` 安装向量依赖、下载校验 BGE 中文模型、构建本地索引并执行 10 题抽样。完成后用 `start.bat` 启动。
2. 本地配置可使用环境变量 `DEEPSEEK_API_KEY`，或在项目根目录的 `.env` 写入同名键值。配置文件、模型和索引都通过 Git 忽略。在侧栏开启“DeepSeek 联网回答”，仅将本次普通科普问题及选中摘要提交给模型。调用会计费。
3. 提问“最近刷牙老出血，是怎么回事？”，展开处理过程，分别查看语义余弦相似度、排序分和原文链接。查看“护理知识库”，输入“假牙”并展开常见问答。
4. 关闭联网开关，回答使用原始中文摘要。索引缺失时回退到字词检索。资料更新后重新执行 `python retrieval.py` 和 `python evaluate.py`，重启应用。

命令行联网示例为 `python -X utf8 core.py --online "多久洗一次牙合适？"`。脚本使用 [DeepSeek 官方接口](https://api-docs.deepseek.com/)，选用 deepseek-flash。系统提示词保存在 model_service.py。引用检查会核对资料编号、数字和部分高风险词，仍可能出现语义偏差。

[数据来源清单](docs/数据来源清单.md) · [切分与检索参数](docs/检索设计.md) · [10 题抽样](docs/检索抽样.md)

## 现场演示

在项目根目录打开 PowerShell，Python 3.12 可直接运行以下命令，无需安装网页依赖。

```powershell
python -X utf8 core.py "最近刷牙老出血，是怎么回事？"
python -X utf8 core.py "多久洗一次牙合适？"
python -X utf8 core.py "我的牙要不要拔？"
git log --oneline -5
```

第一题会显示检索得分、回答和来源，引用 G（牙龈出血）和 B（日常刷牙）。第二题引用 W（洁牙频率）。第三题触发就医边界，不给拔牙结论。

## 打开网页

Windows 首次使用需要网络下载依赖。双击 `start.bat`，或在项目根目录执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

浏览器进入 http://127.0.0.1:8501 。按 Ctrl+C 停止。端口被占用时，可在启动命令末尾添加 `--server.port 8502` 并访问相应端口。依赖已安装后直接执行最后一行即可。

- **智能咨询**　点击示例或输入问题。展开「查看检索与处理过程」核对得分和摘要。问完「第一次洗牙怎么准备」可追问「那多久一次呢？」。
- **症状评估**　选择虚构症状，演示规则如何优先处理紧急信号。
- **洁牙与正畸**　查看就诊资料，选择服务、日期、时段，确认或取消模拟预约。
- **护理知识库**　按主题和关键词筛选摘要，点开来源核对原文。

会话和模拟记录仅存在当前 Streamlit 会话中，刷新可能清空。模拟预约不会联系医院。应用默认只监听本机，打开参考资料链接才会访问来源网站。

## 测试与文件

```powershell
python -X utf8 -m unittest test_core -v
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -v
```

第一条只测后端，第二条包含网页交互。代码与数据分别位于 `core.py`、`app.py`、`style.html` 和 `knowledge.json`。每条中文摘要自带来源标题及链接，摘要并非原文逐字摘录。

[需求说明书](docs/需求说明书.md) · [设计说明书](docs/设计说明书.md) · [六天计划与日志](docs/计划与日志.md)

## 适用范围

课堂原型通过规则分流。否定句、少见同义表达和复合问题可能引起误判。知识库由模型辅助整理，尚待专业复核。后续计划实现动态 Agent 编排和 Docker 部署。仅供健康科普与就医指引，不能替代面诊。
