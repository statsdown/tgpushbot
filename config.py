"""
配置管理模块
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载.env文件
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)


class Config:
    """应用配置"""

    # Telegram Bot配置
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")

    # API配置
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8080"))
    API_SECRET_KEY: str = os.getenv("API_SECRET_KEY", "")

    # 数据库配置
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./tg_push_bot.db")

    # 安全配置
    TOKEN_BIND_IP: bool = os.getenv("TOKEN_BIND_IP", "true").lower() == "true"
    SIGNATURE_EXPIRE_SECONDS: int = int(os.getenv("SIGNATURE_EXPIRE_SECONDS", "300"))
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))

    # 管理员ID列表（多个用逗号分隔）
    ADMIN_IDS: list = [int(uid.strip()) for uid in os.getenv("ADMIN_IDS", "").split(",") if uid.strip()]

    # 日志配置
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "bot.log")


class BotMessages:
    """Bot消息文本"""

    START_MESSAGE = """
👋 欢迎使用 TG消息推送Bot！

我可以帮助您通过API发送模板消息到Telegram。

📋 可用命令：

<b>Token管理：</b>
/token new - 创建新Token
/token list - 查看所有Token
/token delete [token] - 删除Token

<b>模板管理：</b>
/template list - 查看所有模板
/template add - 添加新模板（管理员）
/template edit [id] - 编辑模板（管理员）
/template delete [id] - 删除模板（管理员）

<b>其他：</b>
/help - 显示帮助信息
/broadcast - 广播消息（管理员）

💡 <b>提示：</b> Token是发送消息的凭证，请妥善保管！
"""

    HELP_MESSAGE = """
📖 帮助文档

<b>Token使用说明：</b>
1. 使用 /token new 创建新Token
2. Token是发送消息的关键凭证
3. 首次使用Token时会绑定您的IP
4. 绑定后，使用该IP可以无限次发送消息

<b>API调用示例：</b>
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

<b>签名算法：</b>
signature = MD5(token + timestamp + token)

如有疑问，请联系管理员。
"""

    TOKEN_CREATED = """
✅ <b>Token创建成功！</b>

🔑 Token: <code>{token}</code>

⚠️ <b>请妥善保存！</b>
⚠️ 首次使用该Token时会绑定您的IP地址
"""

    TOKEN_LIST_HEADER = """
📋 您的Token列表：

"""

    TOKEN_LIST_ITEM = """
<b>{index}.</b> Token: <code>{token}</code>
   - 绑定IP: {bound_ip}
   - 创建时间: {created_at}
   - 最后使用: {last_used}
   - 使用次数: {usage_count}
"""

    TOKEN_LIST_EMPTY = "您还没有创建任何Token"

    TOKEN_DELETED = "✅ Token已成功删除"

    TOKEN_NOT_FOUND = "❌ Token不存在"

    TEMPLATE_LIST_HEADER = """
📋 可用模板列表：

"""

    TEMPLATE_LIST_ITEM = """
<b>{index}. {name}</b>
   ID: {template_id}
   内容: {preview}
   变量: {variables}
"""

    TEMPLATE_LIST_EMPTY = "暂无可用模板"

    TEMPLATE_ADDED = "✅ 模板创建成功！模板ID: {template_id}"
    TEMPLATE_UPDATED = "✅ 模板更新成功！"
    TEMPLATE_DELETED = "✅ 模板已删除"
    TEMPLATE_NOT_FOUND = "❌ 模板不存在"

    ADMIN_ONLY = "⚠️ 此命令仅管理员可用"

    CONFIRM_DELETE = "⚠️ 确定要删除吗？回复 'yes' 确认"
    CANCELLED = "操作已取消"

    BROADCAST_PROMPT = "请输入要广播的消息内容："
    BROADCAST_SENT = "✅ 广播消息已发送！发送给 {count} 个用户"

    # 变量类型提示
    VARIABLE_TYPE_HINTS = {
        "number": "纯数字（0-9）",
        "ip": "IP地址（如：192.168.1.1）",
        "domain": "域名（如：example.com）",
        "digits": "数字（可带小数）",
        "choice": "指定选项（从预定义列表选择）",
        "safename": "无违规词的名称",
        "text": "纯文本"
    }


config = Config()
messages = BotMessages()
