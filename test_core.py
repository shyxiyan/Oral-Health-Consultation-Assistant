import unittest

from core import BY_ID, DOCS, LIMIT, ask
from retrieval import EXTRA


class Retrieval(unittest.TestCase):
    def test_knowledge(self):
        cases = {
            "最近刷牙老出血，是怎么回事？": "G",
            "刷牙时牙龈出血怎么办？": "G",
            "多久洗一次牙合适？": "W",
            "洁牙频率如何确定": "W",
            "第一次洗牙怎么准备": "S",
            "牙齿疼怎么办": "T",
            "成人可以戴牙套吗": "O",
            "每天刷牙多长时间？": "B",
            "牙线每天用吗": "F",
        }
        for q, expected in cases.items():
            with self.subTest(question=q):
                r = ask(q)
                self.assertEqual(r["refs"][0], expected)
                self.assertIn(expected, dict(r["hits"]))
                self.assertTrue(all(LIMIT <= v <= 1 for _, v in r["hits"]))
                for key in r["refs"]:
                    self.assertIn(BY_ID[key]["answer"], r["answer"])

    def test_followup(self):
        key = ask("如何准备洁牙")["refs"][0]
        second = ask("那多久一次呢？", key)
        self.assertEqual(second["refs"], ["W"])
        third = ask("去之前要准备什么？", second["refs"][0])
        self.assertEqual(third["refs"], ["S"])
        self.assertFalse(ask("那多久一次呢？")["refs"])

    def test_sources(self):
        self.assertEqual(len(BY_ID), len(DOCS) + len(EXTRA))
        for doc in DOCS:
            self.assertTrue(doc["url"].startswith("https://"))
            if doc["category"] != "就诊提示":
                self.assertIn(doc["id"], ask(doc["title"])["refs"])

    def test_risk_first(self):
        for q, key in [("吞咽困难吃什么药", "E"), ("脸肿还发烧", "A"),
                       ("口腔外伤出血预约洗牙", "U"), ("牙痛剧烈", "U"),
                       ("口腔出血不止", "E"), ("呼吸困难我要预约", "E")]:
            with self.subTest(question=q):
                self.assertEqual(ask(q)["refs"], [key])

    def test_refuse(self):
        for q in ["我的牙要不要拔", "牙疼吃什么药", "牙龈出血帮我确诊"]:
            self.assertEqual(ask(q)["mode"], "就医边界")
        for q in ["", "天气如何", "洗牙多少钱", "牙齿美白", "股票", "癌症治疗"]:
            self.assertEqual(ask(q)["mode"], "资料不足")

    def test_booking(self):
        self.assertEqual(ask("我想预约正畸")["mode"], "预约指引")
