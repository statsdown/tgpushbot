"""
Pydantic数据验证模型
"""
import re
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator
import ipaddress


# ============== API请求/响应模型 ==============

class SendMessageRequest(BaseModel):
    """发送消息请求"""
    template_id: int = Field(..., description="模板ID")
    variables: Dict[str, Any] = Field(default_factory=dict, description="模板变量")
    chat_id: Optional[int] = Field(None, description="目标Chat ID，默认发送到Token所有者")
    user_id: Optional[int] = Field(None, description="目标用户ID")

    class Config:
        json_schema_extra = {
            "example": {
                "template_id": 1,
                "variables": {
                    "name": "张三",
                    "phone": "13800138000"
                }
            }
        }


class SendMessageResponse(BaseModel):
    """发送消息响应"""
    success: bool
    message: str
    message_id: Optional[int] = None
    log_id: Optional[int] = None


class TokenCreateResponse(BaseModel):
    """Token创建响应"""
    token: str
    token_id: int
    message: str


class TokenInfo(BaseModel):
    """Token信息"""
    id: int
    token_plain: str
    bound_ip: Optional[str] = None
    created_at: datetime
    last_used_at: Optional[datetime] = None
    usage_count: int

    class Config:
        from_attributes = True


class TemplateInfo(BaseModel):
    """模板信息"""
    id: int
    name: str
    content: str
    variables: Optional[List[Dict]] = None
    created_by: int
    created_at: datetime

    class Config:
        from_attributes = True


class TemplateListItem(BaseModel):
    """模板列表项"""
    id: int
    name: str
    preview: str
    variables: str

    class Config:
        from_attributes = True


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    detail: Optional[str] = None


# ============== 模板变量验证模型 ==============

class VariableDefinition(BaseModel):
    """变量定义"""
    name: str = Field(..., description="变量名")
    type: str = Field(..., description="变量类型")
    required: bool = Field(True, description="是否必填")
    options: Optional[List[str]] = Field(None, description="选项列表（仅choice类型）")

    @field_validator('type')
    @classmethod
    def validate_type(cls, v):
        allowed_types = ['number', 'ip', 'domain', 'digits', 'choice', 'safename', 'text']
        if v not in allowed_types:
            raise ValueError(f'变量类型必须是: {", ".join(allowed_types)}')
        return v


class VariableValidator:
    """变量验证器"""

    @staticmethod
    def validate_value(value: Any, var_def: VariableDefinition) -> tuple[bool, str]:
        """验证变量值"""
        if not value and var_def.required:
            return False, f"变量 '{var_def.name}' 是必填项"

        if not value:
            return True, "验证通过"

        value_str = str(value)

        # 根据类型验证
        if var_def.type == 'number':
            if not re.match(r'^\d+$', value_str):
                return False, f"变量 '{var_def.name}' 必须是纯数字"
            # 检查长度
            if len(value_str) > 20:
                return False, f"变量 '{var_def.name}' 长度不能超过20位"

        elif var_def.type == 'digits':
            if not re.match(r'^\d+\.?\d*$', value_str):
                return False, f"变量 '{var_def.name}' 必须是数字"
            try:
                float(value_str)
            except ValueError:
                return False, f"变量 '{var_def.name}' 必须是有效的数字"

        elif var_def.type == 'ip':
            try:
                ipaddress.IPv4Address(value_str)
            except ValueError:
                return False, f"变量 '{var_def.name}' 不是有效的IP地址"

        elif var_def.type == 'domain':
            # 简单的域名验证
            if not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9-]*(\.[a-zA-Z0-9][a-zA-Z0-9-]*)+$', value_str):
                return False, f"变量 '{var_def.name}' 不是有效的域名"
            if len(value_str) > 253:
                return False, f"变量 '{var_def.name}' 域名长度不能超过253个字符"

        elif var_def.type == 'choice':
            if var_def.options and value_str not in var_def.options:
                return False, f"变量 '{var_def.name}' 必须是以下值之一: {', '.join(var_def.options)}"

        elif var_def.type == 'safename':
            # 违规词检查在专门的模块中处理
            if len(value_str) < 2 or len(value_str) > 50:
                return False, f"变量 '{var_def.name}' 长度必须在2-50个字符之间"
            # 检查是否包含特殊字符
            if not re.match(r'^[\u4e00-\u9fa5a-zA-Z0-9]+$', value_str):
                return False, f"变量 '{var_def.name}' 只能包含中文、英文和数字"

        elif var_def.type == 'text':
            if len(value_str) > 1000:
                return False, f"变量 '{var_def.name}' 长度不能超过1000个字符"

        return True, "验证通过"

    @staticmethod
    def validate_variables(variables: Dict[str, Any], template_variables: List[Dict]) -> tuple[bool, str]:
        """验证所有变量"""
        # 将模板变量定义转换为对象
        var_defs = [VariableDefinition(**v) for v in template_variables]

        # 检查必填变量是否都提供了
        provided_vars = set(variables.keys())
        required_vars = {v.name for v in var_defs if v.required}

        missing = required_vars - provided_vars
        if missing:
            return False, f"缺少必填变量: {', '.join(missing)}"

        # 验证每个变量
        for var_def in var_defs:
            if var_def.name in variables:
                is_valid, message = VariableValidator.validate_value(variables[var_def.name], var_def)
                if not is_valid:
                    return False, message

        return True, "验证通过"

    @staticmethod
    def render_template(content: str, variables: Dict[str, Any]) -> str:
        """渲染模板"""
        result = content
        for key, value in variables.items():
            placeholder = f"{{{key}}}"
            result = result.replace(placeholder, str(value))

        # 检查是否有未填充的占位符
        remaining = re.findall(r'\{(\w+)\}', result)
        if remaining:
            return None

        return result
