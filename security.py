"""
安全模块 - MD5加密、签名验证
"""
import hashlib
import secrets
import time
from typing import Optional
from config import config


class SecurityUtils:
    """安全工具类"""

    @staticmethod
    def generate_token(length: int = 32) -> str:
        """生成随机Token"""
        return secrets.token_hex(length // 2)

    @staticmethod
    def md5_hash(text: str) -> str:
        """MD5加密"""
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    @staticmethod
    def generate_signature(token: str, timestamp: int) -> str:
        """
        生成签名
        签名算法: MD5(token + timestamp + token)
        """
        raw = f"{token}{timestamp}{token}"
        return SecurityUtils.md5_hash(raw)

    @staticmethod
    def verify_signature(token: str, timestamp: int, signature: str) -> bool:
        """验证签名"""
        expected = SecurityUtils.generate_signature(token, timestamp)
        return secrets.compare_digest(expected, signature)

    @staticmethod
    def is_timestamp_valid(timestamp: int) -> bool:
        """检查时间戳是否在有效期内"""
        current = int(time.time())
        diff = abs(current - timestamp)
        return diff <= config.SIGNATURE_EXPIRE_SECONDS

    @staticmethod
    def validate_token_format(token: str) -> bool:
        """验证Token格式"""
        # Token应该是32位十六进制字符串
        if len(token) != 32:
            return False
        try:
            int(token, 16)
            return True
        except ValueError:
            return False


class IPValidator:
    """IP地址验证"""

    @staticmethod
    def is_valid_ipv4(ip: str) -> bool:
        """验证IPv4地址"""
        try:
            parts = ip.split('.')
            if len(parts) != 4:
                return False
            for part in parts:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            return True
        except (ValueError, AttributeError):
            return False

    @staticmethod
    def is_private_ip(ip: str) -> bool:
        """检查是否为私有IP"""
        try:
            # 10.0.0.0 - 10.255.255.255
            # 172.16.0.0 - 172.31.255.255
            # 192.168.0.0 - 192.168.255.255
            if ip.startswith('10.'):
                return True
            if ip.startswith('172.'):
                parts = ip.split('.')
                if len(parts) == 4:
                    second = int(parts[1])
                    if 16 <= second <= 31:
                        return True
            if ip.startswith('192.168.'):
                return True
            return False
        except (ValueError, AttributeError):
            return False


def get_client_ip(request) -> str:
    """从请求中获取客户端IP"""
    # 尝试从X-Forwarded-For获取（如果使用了代理）
    forwarded = request.headers.get('X-Forwarded-For')
    if forwarded:
        # 取第一个IP
        ip = forwarded.split(',')[0].strip()
        return ip

    # 尝试从X-Real-IP获取
    real_ip = request.headers.get('X-Real-IP')
    if real_ip:
        return real_ip

    # 直接从连接获取
    if request.client:
        return request.client.host

    return "127.0.0.1"
