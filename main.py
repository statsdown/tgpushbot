"""
TG消息推送Bot - 主入口文件

使用方法:
    python main.py

环境变量配置见 .env.example
"""
import asyncio
import logging
import os
import signal
import sys
from contextlib import asynccontextmanager

import uvicorn
from telegram.ext import Application

from config import config
from database import init_db
from bot import setup_bot_handlers


# 配置日志
def setup_logging():
    """配置日志"""
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(config.LOG_FILE, encoding='utf-8')
        ]
    )

    # 第三方库日志级别
    logging.getLogger('telegram').setLevel(logging.INFO)
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)

    return logging.getLogger(__name__)


logger = None


class BotServer:
    """Bot服务器"""

    def __init__(self):
        self.application = None
        self.api_server = None

    async def start(self):
        """启动服务"""
        global logger
        logger = setup_logging()

        logger.info("=" * 50)
        logger.info("TG消息推送Bot 启动中...")
        logger.info("=" * 50)

        # 检查配置
        if not config.TELEGRAM_BOT_TOKEN:
            logger.error("❌ 错误: 未设置 TELEGRAM_BOT_TOKEN")
            logger.error("请在 .env 文件中配置 Telegram Bot Token")
            sys.exit(1)

        # 初始化数据库
        logger.info("初始化数据库...")
        init_db()
        logger.info("✓ 数据库初始化完成")

        # 创建Telegram应用
        logger.info("初始化Telegram Bot...")
        self.application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

        # 设置处理器
        setup_bot_handlers(self.application)

        logger.info("✓ Telegram Bot 初始化完成")

        # 启动API服务器（异步）
        api_config = uvicorn.Config(
            "api:app",
            host=config.API_HOST,
            port=config.API_PORT,
            log_level="info",
            access_log=False
        )
        self.api_server = uvicorn.Server(api_config)

        logger.info(f"✓ API服务将在端口 {config.API_PORT} 启动")

        # 启动Bot轮询
        logger.info("启动Telegram Bot...")
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(drop_pending_updates=True)

        logger.info("=" * 50)
        logger.info("✅ 所有服务启动完成！")
        logger.info(f"API地址: http://{config.API_HOST}:{config.API_PORT}")
        logger.info("=" * 50)

        # 保持运行
        try:
            # 同时运行API服务器
            asyncio.create_task(self.api_server.serve())
            await asyncio.Event().wait()
        except (KeyboardInterrupt, SystemExit):
            logger.info("收到停止信号...")
        finally:
            await self.stop()

    async def stop(self):
        """停止服务"""
        logger.info("正在停止服务...")

        # 停止Bot
        if self.application:
            await self.application.updater.stop()
            await self.application.stop()
            logger.info("✓ Telegram Bot 已停止")

        # 停止API服务器
        if self.api_server:
            self.api_server.should_exit = True
            logger.info("✓ API服务器 已停止")

        logger.info("所有服务已停止")


async def main():
    """主函数"""
    server = BotServer()
    await server.start()


if __name__ == "__main__":
    # Windows兼容
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n程序已退出")
