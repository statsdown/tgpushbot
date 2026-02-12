"""
FastAPI 应用 - HTTP API接口
"""
import logging
import time
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import JSONResponse

from config import config, messages
from database import (
    get_db, init_db, get_token_by_hash, update_token_usage,
    get_template, get_user_by_tg_id
)
from security import SecurityUtils, get_client_ip
from models import SendMessageRequest, SendMessageResponse, ErrorResponse
from badwords import BadWordsFilter
from models import VariableValidator

logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="TG消息推送API",
    description="Token制度的模板消息推送API",
    version="1.0.0"
)

# 简单的内存限流器
rate_limit_storage = {}


def check_rate_limit(token_hash: str, ip: str) -> bool:
    """检查限流"""
    key = f"{token_hash}:{ip}"
    current_minute = int(time.time() / 60)

    if key not in rate_limit_storage:
        rate_limit_storage[key] = {}

    minute_data = rate_limit_storage[key]

    if current_minute not in minute_data:
        minute_data[current_minute] = 0

    if minute_data[current_minute] >= config.RATE_LIMIT_PER_MINUTE:
        return False

    minute_data[current_minute] += 1
    return True


async def verify_auth(
    request: Request,
    x_tg_token: str = Header(..., description="Token"),
    x_tg_timestamp: str = Header(..., description="时间戳"),
    x_tg_signature: str = Header(..., description="签名")
):
    """验证请求认证"""
    # 1. 验证Token格式
    if not SecurityUtils.validate_token_format(x_tg_token):
        raise HTTPException(status_code=401, detail="无效的Token格式")

    # 2. 验证时间戳
    try:
        timestamp = int(x_tg_timestamp)
    except ValueError:
        raise HTTPException(status_code=401, detail="无效的时间戳")

    if not SecurityUtils.is_timestamp_valid(timestamp):
        raise HTTPException(status_code=401, detail="时间戳已过期")

    # 3. 验证签名
    if not SecurityUtils.verify_signature(x_tg_token, timestamp, x_tg_signature):
        raise HTTPException(status_code=401, detail="签名验证失败")

    # 4. 获取Token记录
    token_hash = SecurityUtils.md5_hash(x_tg_token)
    token = get_token_by_hash(next(get_db()), token_hash)

    if not token:
        raise HTTPException(status_code=401, detail="Token不存在或已失效")

    # 5. IP绑定检查
    client_ip = get_client_ip(request)
    if config.TOKEN_BIND_IP and token.bound_ip:
        if token.bound_ip != client_ip:
            # 如果启用了IP绑定且IP不匹配，拒绝请求
            # 但首次绑定时允许通过（在update_token_usage中处理）
            if token.usage_count > 0:
                raise HTTPException(
                    status_code=403,
                    detail=f"IP不匹配。绑定的IP: {token.bound_ip}, 当前IP: {client_ip}"
                )

    # 6. 限流检查
    if not check_rate_limit(token_hash, client_ip):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")

    return token, client_ip


@app.on_event("startup")
async def startup_event():
    """启动事件"""
    # 初始化数据库
    init_db()
    logger.info("数据库初始化完成")


@app.get("/")
async def root():
    """根路径"""
    return {
        "service": "TG消息推送API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.post("/api/v1/send", response_model=SendMessageResponse)
async def send_message(
    request: SendMessageRequest,
    auth: tuple = Depends(verify_auth)
):
    """
    发送模板消息

    需要在Header中包含：
    - X-TG-TOKEN: Token
    - X-TG-TIMESTAMP: 时间戳（秒）
    - X-TG-SIGNATURE: 签名

    签名算法: MD5(token + timestamp + token)
    """
    token, client_ip = auth

    # 获取模板
    template = get_template(next(get_db()), request.template_id)
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")

    # 验证变量
    if template.variables:
        is_valid, error = VariableValidator.validate_variables(
            request.variables,
            template.variables
        )
        if not is_valid:
            raise HTTPException(status_code=400, detail=error)

        # 检查safename类型变量
        for var_def in template.variables:
            if var_def.get('type') == 'safename' and var_def.get('name') in request.variables:
                value = request.variables[var_def['name']]
                is_valid, error = BadWordsFilter.validate_name(value)
                if not is_valid:
                    raise HTTPException(status_code=400, detail=error)

    # 渲染模板
    rendered_message = VariableValidator.render_template(
        template.content,
        request.variables
    )

    if not rendered_message:
        raise HTTPException(status_code=400, detail="模板变量未完全填充")

    # 确定发送目标
    target_chat_id = request.chat_id
    target_user_id = request.user_id

    # 如果没有指定目标，发送到Token所有者
    if not target_chat_id and not target_user_id:
        user = get_user_by_tg_id(next(get_db()), token.user_id)
        if user:
            target_user_id = user.tg_id

    # 发送消息
    message_id = None
    error_message = None
    status = "success"

    try:
        from telegram import Bot
        bot = Bot(token=config.TELEGRAM_BOT_TOKEN)

        if target_chat_id:
            message = await bot.send_message(
                chat_id=target_chat_id,
                text=rendered_message
            )
            message_id = message.message_id
        elif target_user_id:
            message = await bot.send_message(
                chat_id=target_user_id,
                text=rendered_message
            )
            message_id = message.message_id
        else:
            raise HTTPException(status_code=400, detail="未指定发送目标")

    except Exception as e:
        logger.error(f"发送消息失败: {e}")
        status = "failed"
        error_message = str(e)
        raise HTTPException(status_code=500, detail=f"发送失败: {str(e)}")

    finally:
        # 更新Token使用信息
        db = next(get_db())
        token = db.query(
            __import__('database', fromlist=['Token']).Token
        ).filter(
            __import__('database', fromlist=['Token']).Token.id == token.id
        ).first()
        update_token_usage(db, token, client_ip)

        # 记录日志
        from database import create_message_log
        create_message_log(
            db,
            token_id=token.id,
            template_id=request.template_id,
            ip_address=client_ip,
            variables=request.variables,
            status=status,
            error_message=error_message
        )

    return SendMessageResponse(
        success=True,
        message="消息发送成功",
        message_id=message_id
    )


@app.get("/api/v1/template/{template_id}")
async def get_template_info(template_id: int):
    """获取模板信息"""
    template = get_template(next(get_db()), template_id)
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")

    return {
        "id": template.id,
        "name": template.name,
        "content": template.content,
        "variables": template.variables
    }


# 错误处理器
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"未处理的错误: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "服务器内部错误"}
    )
