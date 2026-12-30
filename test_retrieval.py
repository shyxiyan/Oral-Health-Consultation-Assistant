import unittest
from unittest.mock import patch
from core import ask, BY_ID
from model_service import validate
from retrieval import ARTICLES, EXTRA, sections


class DayTwo(unittest.TestCase):
    def test_child_orthodontics(self):
        self.assertEqual(ask("孩子几岁矫正")["refs"], ["D04"])

    def test_catalog(self):
        self.assertGreaterEqual(len({a["url"] for a in ARTICLES}), 30)
        questions = [f["question"] for a in ARTICLES for f in a["faq"]]
        self.assertGreaterEqual(len(set(questions)), 100)
        self.assertGreaterEqual(sum(len(d["answer"]) for d in EXTRA), 10000)
        self.assertEqual(list(sections("123456789", 6, 3)), ["123456", "456789"])

    @patch("model_service.generate")
    def test_private_and_urgent(self, model):
        for q in ("牙痛伴呼吸困难", "我想开药", "手机号12345678900牙痛", "那多久一次呢？", "股票"):
            ask(q, online=True)
        model.assert_not_called()

    @patch("model_service.generate", return_value=(None, "网络中断"))
    def test_fallback(self, model):
        reply = ask("多久洗一次牙合适", online=True)
        model.assert_called_once()
        self.assertIn(BY_ID["W"]["answer"], reply["answer"])
        self.assertIn("回退至本地资料", reply["tools"])

    def test_citations(self):
        sources = [{"id":"G", "text":"牙龈出血"}]
        for part in [{"id":"T", "text":"牙龈出血"}, {"id":"G", "text":"牙龈出血吃药10片"}]:
            self.assertIsNone(validate([part], sources))
        self.assertEqual(validate([{"id":"G", "text":"牙龈出血"}], sources), "[G] 牙龈出血")
