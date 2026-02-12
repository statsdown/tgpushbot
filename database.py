"""
数据库模型和设置
"""
import json
from datetime import datetime
from typing import Optional
from sqlalchemy import create_engine, Column, Integer, String, Boolean, BigInteger, Text, DateTime, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from config import config

# 创建数据库引擎
engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in config.DATABASE_URL else {}
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基类
Base = declarative_base()


class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tg_id = Column(BigInteger, unique=True, nullable=False, index=True)
    username = Column(String(255), nullable=True)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    tokens = relationship("Token", back_populates="user")
    templates = relationship("Template", back_populates="creator")

    def __repr__(self):
        return f"<User(tg_id={self.tg_id}, username={self.username})>"


class Token(Base):
    """Token表"""
    __tablename__ = "tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_hash = Column(String(32), unique=True, nullable=False, index=True)
    token_plain = Column(String(32), nullable=False)  # 明文Token，仅创建时显示一次
    user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    bound_ip = Column(String(45), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)
    usage_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)

    user = relationship("User", back_populates="tokens")
    message_logs = relationship("MessageLog", back_populates="token")

    def __repr__(self):
        return f"<Token(hash={self.token_hash[:8]}..., user_id={self.user_id})>"


class Template(Base):
    """模板表"""
    __tablename__ = "templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    variables = Column(JSON, nullable=True)  # 变量定义
    created_by = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    creator = relationship("User", back_populates="templates")
    message_logs = relationship("MessageLog", back_populates="template")

    def __repr__(self):
        return f"<Template(name={self.name}, id={self.id})>"


class MessageLog(Base):
    """消息日志表"""
    __tablename__ = "messages_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_id = Column(Integer, ForeignKey("tokens.id"), nullable=False)
    template_id = Column(Integer, ForeignKey("templates.id"), nullable=True)
    ip_address = Column(String(45), nullable=True)
    variables = Column(JSON, nullable=True)
    status = Column(String(20), default="pending")  # pending, success, failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    token = relationship("Token", back_populates="message_logs")
    template = relationship("Template", back_populates="message_logs")

    def __repr__(self):
        return f"<MessageLog(id={self.id}, status={self.status})>"


def init_db():
    """初始化数据库表"""
    Base.metadata.create_all(bind=engine)


def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_user_by_tg_id(db, tg_id: int) -> Optional[User]:
    """通过Telegram ID获取用户"""
    return db.query(User).filter(User.tg_id == tg_id).first()


def create_user(db, tg_id: int, username: str = None, first_name: str = None, last_name: str = None, is_admin: bool = False) -> User:
    """创建或更新用户"""
    user = get_user_by_tg_id(db, tg_id)
    if user:
        user.username = username
        user.first_name = first_name
        user.last_name = last_name
    else:
        user = User(
            tg_id=tg_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            is_admin=is_admin
        )
        db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_token_by_hash(db, token_hash: str) -> Optional[Token]:
    """通过Token哈希获取Token"""
    return db.query(Token).filter(Token.token_hash == token_hash, Token.is_active == True).first()


def create_token(db, token_plain: str, token_hash: str, user_id: int) -> Token:
    """创建新Token"""
    token = Token(
        token_plain=token_plain,
        token_hash=token_hash,
        user_id=user_id,
        is_active=True
    )
    db.add(token)
    db.commit()
    db.refresh(token)
    return token


def get_user_tokens(db, user_id: int) -> list:
    """获取用户的所有Token"""
    return db.query(Token).filter(Token.user_id == user_id).all()


def delete_token(db, token_id: int, user_id: int) -> bool:
    """删除Token"""
    token = db.query(Token).filter(Token.id == token_id, Token.user_id == user_id).first()
    if token:
        token.is_active = False
        db.commit()
        return True
    return False


def update_token_usage(db, token: Token, ip_address: str):
    """更新Token使用信息"""
    if not token.bound_ip:
        token.bound_ip = ip_address
    token.last_used_at = datetime.utcnow()
    token.usage_count += 1
    db.commit()


def get_template(db, template_id: int) -> Optional[Template]:
    """获取模板"""
    return db.query(Template).filter(Template.id == template_id, Template.is_active == True).first()


def get_all_templates(db) -> list:
    """获取所有模板"""
    return db.query(Template).filter(Template.is_active == True).all()


def create_template(db, name: str, content: str, variables: list, created_by: int) -> Template:
    """创建模板"""
    template = Template(
        name=name,
        content=content,
        variables=variables,
        created_by=created_by,
        is_active=True
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def update_template(db, template_id: int, name: str = None, content: str = None, variables: list = None) -> bool:
    """更新模板"""
    template = db.query(Template).filter(Template.id == template_id).first()
    if template:
        if name:
            template.name = name
        if content:
            template.content = content
        if variables is not None:
            template.variables = variables
        db.commit()
        return True
    return False


def delete_template(db, template_id: int) -> bool:
    """删除模板"""
    template = db.query(Template).filter(Template.id == template_id).first()
    if template:
        template.is_active = False
        db.commit()
        return True
    return False


def create_message_log(db, token_id: int, template_id: int, ip_address: str, variables: dict, status: str, error_message: str = None) -> MessageLog:
    """创建消息日志"""
    log = MessageLog(
        token_id=token_id,
        template_id=template_id,
        ip_address=ip_address,
        variables=variables,
        status=status,
        error_message=error_message
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log
