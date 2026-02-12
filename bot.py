"""
Telegram Bot 处理器
"""
import asyncio
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, ConversationHandler, CallbackQueryHandler, ContextTypes, filters

from config import config, messages
from database import (
    init_db, get_db, create_user, get_user_by_tg_id,
    create_token, get_user_tokens, delete_token,
    get_all_templates, get_template, create_template, update_template, delete_template
)
from security import SecurityUtils
from badwords import BadWordsFilter
from models import VariableDefinition

logger = logging.getLogger(__name__)

#  conversation states
(
    STATE_WAITING_TEMPLATE_NAME,
    STATE_WAITING_TEMPLATE_CONTENT,
    STATE_WAITING_TEMPLATE_VARIABLES,
    STATE_WAITING_EDIT_NAME,
    STATE_WAITING_EDIT_CONTENT,
    STATE_WAITING_EDIT_VARIABLES,
    STATE_WAITING_CONFIRM_DELETE,
    STATE_WAITING_BROADCAST,
) = range(8)


class BotHandlers:
    """Bot处理器类"""

    def __init__(self, application: Application):
        self.application = application
        self.db_session = next(get_db())

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /start 命令"""
        user = update.effective_user
        if not user:
            return

        # 创建或更新用户
        is_admin = user.id in config.ADMIN_IDS
        create_user(
            self.db_session,
            tg_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            is_admin=is_admin
        )

        # 发送欢迎消息
        await update.message.reply_text(
            messages.START_MESSAGE,
            parse_mode='HTML',
            reply_markup=self._get_main_keyboard()
        )

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /help 命令"""
        await update.message.reply_text(
            messages.HELP_MESSAGE,
            parse_mode='HTML'
        )

    def _get_main_keyboard(self):
        """获取主键盘"""
        keyboard = [
            ["📱 Token管理"],
            ["📋 模板列表", "➕ 添加模板"],
            ["❓ 帮助"]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    # ============== Token管理 ==============

    async def token_new_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /token new 命令"""
        user = update.effective_user

        # 生成新Token
        token_plain = SecurityUtils.generate_token()
        token_hash = SecurityUtils.md5_hash(token_plain)

        # 创建Token
        token = create_token(
            self.db_session,
            token_plain=token_plain,
            token_hash=token_hash,
            user_id=user.id
        )

        # 发送Token给用户
        text = messages.TOKEN_CREATED.format(token=token_plain)
        await update.message.reply_text(
            text,
            parse_mode='HTML'
        )
        logger.info(f"User {user.id} created new token {token.id}")

    async def token_list_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /token list 命令"""
        user = update.effective_user

        tokens = get_user_tokens(self.db_session, user.id)

        if not tokens:
            await update.message.reply_text(messages.TOKEN_LIST_EMPTY)
            return

        text = messages.TOKEN_LIST_HEADER
        for i, token in enumerate(tokens, 1):
            bound_ip = token.bound_ip or "未绑定"
            created_at = token.created_at.strftime("%Y-%m-%d %H:%M")
            last_used = token.last_used_at.strftime("%Y-%m-%d %H:%M") if token.last_used_at else "未使用"

            text += messages.TOKEN_LIST_ITEM.format(
                index=i,
                token=token.token_plain[:8] + "...",
                bound_ip=bound_ip,
                created_at=created_at,
                last_used=last_used,
                usage_count=token.usage_count
            )

        await update.message.reply_text(text, parse_mode='HTML')

    async def token_delete_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /token delete 命令"""
        user = update.effective_user
        args = context.args

        if not args:
            await update.message.reply_text("请提供Token（输入Token的前8位）：")
            return

        # 查找Token
        token_prefix = args[0].strip()
        tokens = get_user_tokens(self.db_session, user.id)

        matched_tokens = [t for t in tokens if t.token_plain.startswith(token_prefix)]

        if not matched_tokens:
            await update.message.reply_text(messages.TOKEN_NOT_FOUND)
            return

        if len(matched_tokens) > 1:
            text = "找到多个匹配的Token，请输入更多字符：\n"
            for t in matched_tokens:
                text += f"- {t.token_plain[:12]}...\n"
            await update.message.reply_text(text)
            return

        # 删除Token
        token = matched_tokens[0]
        delete_token(self.db_session, token.id, user.id)
        await update.message.reply_text(messages.TOKEN_DELETED)
        logger.info(f"User {user.id} deleted token {token.id}")

    # ============== 模板管理 ==============

    async def template_list_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /template list 命令"""
        templates = get_all_templates(self.db_session)

        if not templates:
            await update.message.reply_text(messages.TEMPLATE_LIST_EMPTY)
            return

        text = messages.TEMPLATE_LIST_HEADER
        for i, template in enumerate(templates, 1):
            # 预览内容
            preview = template.content[:50] + "..." if len(template.content) > 50 else template.content

            # 变量列表
            variables = template.variables or []
            var_str = ", ".join([v.get('name', '') for v in variables]) if variables else "无"

            text += messages.TEMPLATE_LIST_ITEM.format(
                index=i,
                name=template.name,
                template_id=template.id,
                preview=preview,
                variables=var_str
            )

        await update.message.reply_text(text, parse_mode='HTML')

    async def template_add_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """开始添加模板"""
        user = update.effective_user

        # 检查管理员权限
        if user.id not in config.ADMIN_IDS:
            await update.message.reply_text(messages.ADMIN_ONLY)
            return ConversationHandler.END

        await update.message.reply_text("请输入模板名称：")
        return STATE_WAITING_TEMPLATE_NAME

    async def template_add_name(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """获取模板名称"""
        name = update.message.text.strip()

        # 验证名称
        is_valid, error = BadWordsFilter.check_template_name(name)
        if not is_valid:
            await update.message.reply_text(f"❌ {error}\n请重新输入模板名称：")
            return STATE_WAITING_TEMPLATE_NAME

        context.user_data['template_name'] = name
        await update.message.reply_text(
            "请输入模板内容（使用 {变量名} 作为占位符）：\n\n"
            "示例：您好 {name}，您的验证码是 {code}"
        )
        return STATE_WAITING_TEMPLATE_CONTENT

    async def template_add_content(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """获取模板内容"""
        content = update.message.text.strip()

        # 验证内容
        is_valid, error = BadWordsFilter.check_template_content(content)
        if not is_valid:
            await update.message.reply_text(f"❌ {error}\n请重新输入模板内容：")
            return STATE_WAITING_TEMPLATE_CONTENT

        # 提取变量
        import re
        variables = re.findall(r'\{(\w+)\}', content)

        if not variables:
            await update.message.reply_text("❌ 模板内容中未找到变量占位符\n请重新输入：")
            return STATE_WAITING_TEMPLATE_CONTENT

        # 去重
        variables = list(set(variables))

        context.user_data['template_content'] = content
        context.user_data['template_variables'] = variables

        # 让用户确认变量类型
        text = f"检测到以下变量：\n"
        for i, var in enumerate(variables, 1):
            text += f"{i}. {{{var}}}\n"

        text += "\n请按顺序输入每个变量的类型（用逗号分隔）：\n"
        text += "可选类型：\n"
        for key, value in messages.VARIABLE_TYPE_HINTS.items():
            text += f"  - {key}: {value}\n"

        await update.message.reply_text(text)
        return STATE_WAITING_TEMPLATE_VARIABLES

    async def template_add_variables(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """获取变量类型"""
        user = update.effective_user
        types_input = update.message.text.strip()

        variables = context.user_data['template_variables']
        types = [t.strip() for t in types_input.split(',')]

        # 验证类型数量
        if len(types) != len(variables):
            await update.message.reply_text(
                f"❌ 变量数量不匹配。需要 {len(variables)} 个类型，您提供了 {len(types)} 个。\n"
                "请重新输入："
            )
            return STATE_WAITING_TEMPLATE_VARIABLES

        # 验证类型有效性
        allowed_types = list(messages.VARIABLE_TYPE_HINTS.keys())
        for t in types:
            if t not in allowed_types:
                await update.message.reply_text(
                    f"❌ 无效的类型 '{t}'\n可选类型：{', '.join(allowed_types)}\n请重新输入："
                )
                return STATE_WAITING_TEMPLATE_VARIABLES

        # 构建变量定义
        var_definitions = []
        for var_name, var_type in zip(variables, types):
            var_def = {
                "name": var_name,
                "type": var_type,
                "required": True
            }
            var_definitions.append(var_def)

        # 创建模板
        template = create_template(
            self.db_session,
            name=context.user_data['template_name'],
            content=context.user_data['template_content'],
            variables=var_definitions,
            created_by=user.id
        )

        await update.message.reply_text(
            messages.TEMPLATE_ADDED.format(template_id=template.id)
        )
        logger.info(f"User {user.id} created template {template.id}")

        # 清理用户数据
        context.user_data.clear()
        return ConversationHandler.END

    async def template_delete_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """处理 /template delete 命令"""
        user = update.effective_user
        args = context.args

        # 检查管理员权限
        if user.id not in config.ADMIN_IDS:
            await update.message.reply_text(messages.ADMIN_ONLY)
            return

        if not args:
            await update.message.reply_text("请提供模板ID")
            return

        try:
            template_id = int(args[0])
        except ValueError:
            await update.message.reply_text("无效的模板ID")
            return

        template = get_template(self.db_session, template_id)
        if not template:
            await update.message.reply_text(messages.TEMPLATE_NOT_FOUND)
            return

        delete_template(self.db_session, template_id)
        await update.message.reply_text(messages.TEMPLATE_DELETED)
        logger.info(f"User {user.id} deleted template {template_id}")

    # ============== 广播 ==============

    async def broadcast_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """开始广播"""
        user = update.effective_user

        # 检查管理员权限
        if user.id not in config.ADMIN_IDS:
            await update.message.reply_text(messages.ADMIN_ONLY)
            return ConversationHandler.END

        await update.message.reply_text(messages.BROADCAST_PROMPT)
        return STATE_WAITING_BROADCAST

    async def broadcast_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """发送广播"""
        message_text = update.message.text
        user = update.effective_user

        # 获取所有用户
        from database import get_user_by_tg_id
        users = self.db_session.query(
            __import__('database', fromlist=['User']).User
        ).all()

        success_count = 0
        failed_count = 0

        for db_user in users:
            try:
                await self.application.bot.send_message(
                    chat_id=db_user.tg_id,
                    text=message_text
                )
                success_count += 1
            except Exception as e:
                logger.error(f"Failed to send to {db_user.tg_id}: {e}")
                failed_count += 1

        await update.message.reply_text(
            f"✅ 广播完成！\n成功: {success_count}\n失败: {failed_count}"
        )

        logger.info(f"User {user.id} broadcast message to {success_count} users")
        return ConversationHandler.END

    async def cancel_conversation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """取消对话"""
        await update.message.reply_text(messages.CANCELLED)
        context.user_data.clear()
        return ConversationHandler.END


def setup_bot_handlers(application: Application):
    """设置Bot处理器"""
    handlers = BotHandlers(application)

    # 命令处理器
    application.add_handler(CommandHandler("start", handlers.start_command))
    application.add_handler(CommandHandler("help", handlers.help_command))
    application.add_handler(CommandHandler("token", handlers.token_new_command, filters=filters.Regex(r'^new$') & ~filters.COMMAND))
    application.add_handler(CommandHandler("token", handlers.token_list_command, filters=filters.Regex(r'^list$') & ~filters.COMMAND))
    application.add_handler(CommandHandler("token", handlers.token_delete_command))
    application.add_handler(CommandHandler("template", handlers.template_list_command, filters=filters.Regex(r'^list$') & ~filters.COMMAND))
    application.add_handler(CommandHandler("template", handlers.template_delete_command))

    # Token new 命令
    async def token_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await handlers.token_new_command(update, context)

    async def token_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await handlers.token_list_command(update, context)

    # 使用正则表达式处理 /token 命令
    application.add_handler(CommandHandler("token", lambda u, c: handlers.token_new_command(u, c)))

    # 模板列表
    application.add_handler(CommandHandler("template", handlers.template_list_command))

    # 添加模板对话
    add_template_conv = ConversationHandler(
        entry_points=[CommandHandler("template", handlers.template_add_start)],
        states={
            STATE_WAITING_TEMPLATE_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.template_add_name)],
            STATE_WAITING_TEMPLATE_CONTENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.template_add_content)],
            STATE_WAITING_TEMPLATE_VARIABLES: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.template_add_variables)],
        },
        fallbacks=[CommandHandler("cancel", handlers.cancel_conversation)]
    )
    application.add_handler(add_template_conv)

    # 广播对话
    broadcast_conv = ConversationHandler(
        entry_points=[CommandHandler("broadcast", handlers.broadcast_start)],
        states={
            STATE_WAITING_BROADCAST: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.broadcast_message)],
        },
        fallbacks=[CommandHandler("cancel", handlers.cancel_conversation)]
    )
    application.add_handler(broadcast_conv)

    return handlers
