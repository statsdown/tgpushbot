---
AIGC:
    ContentProducer: Minimax Agent AI
    ContentPropagator: Minimax Agent AI
    Label: AIGC
    ProduceID: "00000000000000000000000000000000"
    PropagateID: "00000000000000000000000000000000"
    ReservedCode1: 304502202dee8788cc7f5353f5d3bf6ae73815af719a519550510eb0e3f9943bdde2d30e022100c07f773f4cbd7a6e2e6d35589e73b04556767e74cebb1cbad1977d282ff4d662
    ReservedCode2: 3044022008ae2a8fe58d9a22ad56b15520fb3c9aac19f3aafd0d22383f2e0e0e2af6be7b022004b0b815f34ac61a582e7c6cc415a69d2789cd89b08bb16729d02bbec958d555
---

# TG消息推送Bot

Token制度的Telegram消息推送系统，支持模板消息、变量验证和违规词过滤。

## 功能特性

- ✅ **Token管理** - 创建、查看、删除Token
- ✅ **IP绑定** - Token首次使用时自动绑定IP
- ✅ **模板系统** - 支持自定义消息模板
- ✅ **变量验证** - 支持多种变量类型验证
- ✅ **违规词过滤** - 内置违规词库过滤
- ✅ **API接口** - HTTP API调用发送消息
- ✅ **签名验证** - MD5签名防篡改
- ✅ **限流保护** - 每分钟请求限制

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/your-repo/tg-push-bot.git
cd tg-push-bot
```

### 2. 配置环境

```bash
cp .env.example .env
# 编辑 .env 文件，填入配置
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 运行

```bash
python main.py
```

## 配置说明

| 环境变量 | 说明 | 示例 |
|---------|------|------|
| TELEGRAM_BOT_TOKEN | Telegram Bot Token | 123456789:ABCdefGHIjkl... |
| API_HOST | API服务地址 | 0.0.0.0 |
| API_PORT | API服务端口 | 8080 |
| TOKEN_BIND_IP | 是否启用IP绑定 | true/false |
| ADMIN_IDS | 管理员Telegram ID | 123456789 |
| RATE_LIMIT_PER_MINUTE | 每分钟限流 | 10 |

## 命令说明

### 用户命令

```
/start           - 启动Bot，显示菜单
/help            - 显示帮助信息
/token new       - 创建新Token
/token list      - 查看所有Token
/token delete    - 删除Token
/template list   - 查看所有模板
```

### 管理员命令

```
/template add    - 添加新模板
/template edit   - 编辑模板
/template delete - 删除模板
/broadcast       - 广播消息
```

## API使用说明

### 发送消息

```bash
POST /api/v1/send
Headers:
  X-TG-TOKEN: your_token
  X-TG-TIMESTAMP: 1234567890
  X-TG-SIGNATURE: md5(token+timestamp+token)

Body:
{
  "template_id": 1,
  "variables": {
    "name": "张三",
    "phone": "13800138000"
  }
}
```

### 签名算法

```python
import hashlib
import time

token = "your_token"
timestamp = int(time.time())
signature = hashlib.md5(f"{token}{timestamp}{token}".encode()).hexdigest()
```

## 模板变量类型

| 类型 | 说明 | 示例 |
|------|------|------|
| number | 纯数字 | 13800138000 |
| ip | IP地址 | 192.168.1.1 |
| domain | 域名 | example.com |
| digits | 数字 | 3.14 |
| choice | 指定选项 | 选项1,选项2,选项3 |
| safename | 无违规词名称 | 张三 |
| text | 纯文本 | 任意文本 |

## 部署

### 使用systemd（推荐）

```bash
# 复制服务文件
sudo cp tg-push-bot.service /etc/systemd/system/

# 启动服务
sudo systemctl start tg-push-bot

# 开机自启
sudo systemctl enable tg-push-bot
```

### 使用Docker

```dockerfile
FROM python:3.10-slim

WORKDIR /app
COPY . .
RUN pip install -r requirements.txt

CMD ["python", "main.py"]
```

## 项目结构

```
tg-push-bot/
├── bot.py          # Telegram Bot处理器
├── api.py          # FastAPI接口
├── config.py       # 配置管理
├── database.py    # 数据库模型
├── models.py       # Pydantic模型
├── security.py     # 安全工具
├── badwords.py     # 违规词库
├── main.py         # 主入口
├── requirements.txt
└── .env.example
```

## 安全建议

1. **保护Token** - Token是发送消息的凭证，请妥善保管
2. **启用IP绑定** - 建议启用，首次使用后绑定IP
3. **限制API访问** - 使用防火墙限制API端口访问
4. **定期备份** - 定期备份数据库文件

## License

MIT License
