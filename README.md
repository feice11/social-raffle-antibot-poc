# Social Raffle Anti-Bot & Growth Audit Workbench 🎯

专为 **X (Twitter) / Reddit 增长运营与抽奖获客活动** 设计的防机器人清洗与可审计公平抽样工作台。

## 核心能力
- **多维水军 / 机器人自动拦截**：综合识别注册天数过短、粉丝/关注畸形比例、模板刷屏文案（文本归一化计数）、同秒并发集群爆发与疑似批量数字后缀账号。
- **SHA-256 可复核公平抽样**：基于公开随机种子对真实合格用户生成不可篡改哈希排序与审计摘要，杜绝黑箱争议。
- **CSV / JSON 批量导入 + Web 可视化台**：支持直接上传运营导出名单一键清洗出奖。

## 快速运行与测试
```bash
pip install -r requirements.txt
pytest -v
uvicorn app:app --host 127.0.0.1 --port 18090
```
