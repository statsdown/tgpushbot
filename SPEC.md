---
AIGC:
    ContentProducer: Minimax Agent AI
    ContentPropagator: Minimax Agent AI
    Label: AIGC
    ProduceID: "00000000000000000000000000000000"
    PropagateID: "00000000000000000000000000000000"
    ReservedCode1: 3045022100bbb33101c3938569ec269dab1ddc9e7cea9dbd94fbffad260fd7431c108ec73b022013faed7d9330737365c695ab4c74097c4e4aeb5ee5e368134287e71903784f1c
    ReservedCode2: 3044022029c4f834203d1371fad1a6074b554399fcf10c84abf96be9f87c322ca47c0de10220633274e475cc5ec429941c4ff2886a2abd3c2b9ab3ea8a95e63b790f07c79a88
---

# Telegram消息推送Bot系统设计文档

## 1. 项目概述

**项目名称**: TG消息推送系统 (TG-Push-Bot)
**项目类型**: Telegram Bot + HTTP API服务
**核心功能**: Token制度的模板消息推送系统，支持管理员管理消息模板，用户通过API发送模板消息
**目标用户**: 需要通过程序向Telegram发送消息的开发者/系统

## 2. 技术栈选择

### 推荐技术栈
- **Python 3.10+** - 异步编程，高并发处理
- **python-telegram-bot 20.x** - 官方异步库，高效稳定
- **FastAPI** - 异步HTTP API服务
- **SQLite** - 轻量级数据库，适合中小规模
- **Pydantic** - 数据验证

### 架构设计
```
┌─────────────────┐     ┌─────────────────┐
│  Telegram Bot   │────▶│   FastAPI API   │
│  (用户交互界面)  │     │  (消息推送接口)  │
└─────────────────┘     └────────┬────────┘
                                 │
                        ┌────────▼────────┐
                        │    SQLite      │
                        │   (数据存储)    │
                        └─────────────────┘
```

## 3. 功能模块详细设计

### 3.1 Telegram Bot命令

| 命令 | 描述 | 权限 |
|------|------|------|
| `/start` | 启动机器人，显示主菜单 | 所有人 |
| `/help` | 显示帮助信息 | 所有人 |
| `/token new` | 创建新Token | 所有人 |
| `/token list` | 列出所有Token | 所有人 |
| `/token delete <token>` | 删除指定Token | 所有人 |
| `/template list` | 列出所有模板 | 所有人 |
| `/template add` | 添加新模板 | 管理员 |
| `/template edit <id>` | 编辑模板 | 管理员 |
| `/template delete <id>` | 删除模板 | 管理员 |
| `/broadcast` | 广播消息 | 管理员 |

### 3.2 Token系统

**创建Token流程：**
1. 用户发送 `/token new`
2. Bot生成随机Token（32位）
3. Token使用MD5加密存储
4. 首次使用时绑定IP
5. 绑定后同一IP可无限使用

**Token数据结构：**
```python
{
    "id": "主键ID",
    "token": "MD5加密后的token",
    "user_id": "创建者Telegram ID",
    "bound_ip": "首次绑定的IP地址",
    "created_at": "创建时间",
    "last_used_at": "最后使用时间",
    "usage_count": "使用次数"
}
```

### 3.3 API接口设计

**消息推送接口：**
```
POST /api/v1/send
Headers:
  - X-TG-TOKEN: <token>
  - X-TG-TIMESTAMP: <时间戳>
  - X-TG-SIGNATURE: <签名>
Body:
  {
    "template_id": 1,
    "variables": {
      "name": "张三",
      "phone": "13800138000"
    }
  }
```

**签名算法：**
```
signature = MD5(token + timestamp + secret_key)
secret_key = token  # 使用token作为密钥
```

### 3.4 模板系统

**模板变量类型：**
| 类型 | 描述 | 验证规则 |
|------|------|----------|
| `number` | 纯数字 | 仅包含0-9 |
| `ip` | IP地址 | 合法IPv4格式 |
| `domain` | 域名 | 合法域名格式 |
| `digits` | 数字 | 可带小数点 |
| `choice` | 指定选项 | 预定义选项列表 |
| `safename` | 无违规词名称 | 内置违规词库过滤 |
| `text` | 纯文本 | 无特殊验证 |

**模板数据结构：**
```python
{
    "id": "模板ID",
    "name": "模板名称",
    "content": "模板内容（包含变量占位符）",
    "variables": [
        {
            "name": "变量名",
            "type": "变量类型",
            "required": true/false,
            "options": ["选项列表"]  # 仅choice类型需要
        }
    ],
    "created_by": "创建者ID",
    "created_at": "创建时间",
    "is_active": true/false
}
```

### 3.5 违规词库

**内置违规词类别：**
- 政治相关
- 色情低俗
- 暴力血腥
- 诈骗赌博
- 敏感人物
- 违禁物品

**过滤范围：**
- 模板名称
- 模板内容（可选开启）
- safename类型变量

## 4. 数据库设计

### 表结构

**users表：**
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(255),
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**tokens表：**
```sql
CREATE TABLE tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash VARCHAR(32) UNIQUE NOT NULL,
    user_id BIGINT NOT NULL,
    bound_ip VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used_at TIMESTAMP,
    usage_count INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (user_id) REFERENCES users(tg_id)
);
```

**templates表：**
```sql
CREATE TABLE templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    variables JSON,
    created_by BIGINT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (created_by) REFERENCES users(tg_id)
);
```

**messages_log表：**
```sql
CREATE TABLE messages_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_id INTEGER NOT NULL,
    template_id INTEGER,
    ip_address VARCHAR(45),
    variables JSON,
    status VARCHAR(20),
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (token_id) REFERENCES tokens(id),
    FOREIGN KEY (template_id) REFERENCES templates(id)
);
```

## 5. 安全设计

### 5.1 认证流程
1. Token使用MD5加密存储（防止数据库泄露）
2. API调用需要携带Token、Timestamp、Signature
3. Timestamp有效期5分钟（防止重放攻击）
4. 首次使用绑定IP（可选安全增强）

### 5.2 限流机制
- 每个Token每分钟最多10次请求
- 单次请求最大模板变量数：20
- 单条消息最大长度：4096字符

### 5.3 敏感操作保护
- 删除Token需要二次确认
- 管理员操作需要确认

## 6. 部署配置

### 6.1 环境要求
- Python 3.10+
- 2GB RAM
- 10GB SSD

### 6.2 依赖包
```
python-telegram-bot>=20.0
fastapi>=0.100.0
uvicorn>=0.23.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
python-dotenv>=1.0.0
```

### 6.3 启动方式
```bash
# 安装依赖
pip install -r requirements.txt

# 启动Bot和API服务
python main.py

# 或使用systemd服务
sudo cp tg-push-bot.service /etc/systemd/system/
sudo systemctl enable tg-push-bot
sudo systemctl start tg-push-bot
```

## 7. 待完善功能

根据用户需求，以下功能已包含：
- ✅ Token创建/列表/删除
- ✅ Token绑定IP
- ✅ MD5加密
- ✅ 模板系统
- ✅ 变量类型验证
- ✅ 违规词库

**可扩展功能：**
- Web管理界面
- 消息发送统计
- Token使用报表
- 多Bot支持
