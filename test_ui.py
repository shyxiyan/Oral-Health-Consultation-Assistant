import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest


class Frontend(unittest.TestCase):
    def setUp(self):
        self.ui = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=15).run()
        self.assertFalse(self.ui.exception)

    def press(self, label):
        next(b for b in self.ui.button if b.label == label).click().run()
        self.assertFalse(self.ui.exception)

    def test_chat(self):
        self.press("最近刷牙老出血，是怎么回事？")
        self.assertEqual(len(self.ui.chat_message), 2)
        self.assertTrue(self.ui.expander)
        self.ui.chat_input[0].set_value("我的牙要不要拔？").run()
        self.assertIn("面诊", self.ui.warning[0].value)
        self.press("新建对话")
        self.assertFalse(self.ui.chat_message)

    def test_assess(self):
        self.press("症状评估")
        self.ui.multiselect[0].select("吞咽困难")
        self.press("查看就诊建议")
        self.assertIn("急诊", self.ui.error[0].value)

    def test_three_turns(self):
        for q, expected in [("第一次洗牙怎么准备", "S"), ("那多久一次呢？", "W"),
                            ("去之前要准备什么？", "S")]:
            self.ui.chat_input[0].set_value(q).run()
            self.assertFalse(self.ui.exception)
            self.assertEqual(self.ui.session_state["history"][0][-1][1]["refs"], [expected])
        self.press("新建对话")
        self.press("第一次洗牙怎么准备")
        self.assertEqual(len(self.ui.chat_message), 6)

    def test_appointment(self):
        self.press("洁牙与正畸")
        self.press("确认模拟预约")
        self.assertEqual(len(self.ui.session_state["appointments"]), 1)
        self.press("取消")
        self.assertFalse(self.ui.session_state["appointments"])

    def test_library(self):
        self.press("护理知识库")
        self.ui.text_input[0].set_value("牙线").run()
        self.assertIn("牙缝清洁", [item.value for item in self.ui.subheader])
        self.ui.button(key="F").click().run()
        self.assertEqual(self.ui.session_state["history"][0][-1][1]["refs"], ["F"])
