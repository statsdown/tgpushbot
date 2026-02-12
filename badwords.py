"""
违规词库 - 敏感词过滤
"""
import re
from typing import List, Set, Tuple


class BadWordsFilter:
    """违规词过滤器"""

    # 违规词库（按类别分组）
    WORDS = {
        # 政治敏感
        "political": [
            "六四", "天安门事件", "法轮功", "全能神", "门徒会",
            "渗透", "颠覆", "分裂", "暴动", "武装叛乱"
        ],
        # 色情低俗
        "porn": [
            "色情", "黄色", "成人", "AV", "苍井空", "波多野结衣",
            "援交", "约炮", "一夜情", "买春", "卖淫", "嫖娼"
        ],
        # 暴力血腥
        "violence": [
            "杀人", "凶手", "分尸", "砍杀", "枪杀", "爆炸",
            "恐怖袭击", "自杀", "自残", "暴力"
        ],
        # 赌博诈骗
        "fraud": [
            "赌博", "博彩", "时时彩", "地下赌场", "庄家",
            "诈骗", "电信诈骗", "传销", "骗局", "资金盘"
        ],
        # 违禁物品
        "prohibited": [
            "毒品", "大麻", "海洛因", "冰毒", "K粉",
            "枪支", "弹药", "武器", "假证", "代孕"
        ],
        # 金融诈骗
        "financial": [
            "资金盘", "虚拟币", "ICO", "空气币", "传销币",
            "跑路", "非法集资", "洗钱"
        ],
        # 其他敏感
        "other": [
            "自杀", "上吊", "割腕", "服毒"
        ]
    }

    # 编译正则表达式以提高效率
    _pattern: re.Pattern = None

    @classmethod
    def _get_pattern(cls) -> re.Pattern:
        """获取编译后的正则表达式"""
        if cls._pattern is None:
            # 将所有词合并为一个正则表达式
            all_words = []
            for category, words in cls.WORDS.items():
                all_words.extend(words)

            # 创建忽略大小写的模式
            pattern = '|'.join(re.escape(word) for word in all_words)
            cls._pattern = re.compile(pattern, re.IGNORECASE)

        return cls._pattern

    @classmethod
    def has_bad_word(cls, text: str) -> Tuple[bool, List[str]]:
        """
        检查文本是否包含违规词
        返回: (是否包含违规词, 违规词列表)
        """
        if not text:
            return False, []

        pattern = cls._get_pattern()
        matches = pattern.findall(text)

        if matches:
            # 去重
            unique_matches = list(set(matches))
            return True, unique_matches

        return False, []

    @classmethod
    def filter_text(cls, text: str, replace_char: str = '*') -> str:
        """
        过滤文本中的违规词
        """
        if not text:
            return text

        pattern = cls._get_pattern()

        def replace_func(match):
            word = match.group(0)
            return replace_char * len(word)

        return pattern.sub(replace_func, text)

    @classmethod
    def validate_name(cls, name: str) -> Tuple[bool, str]:
        """
        验证名称是否合规
        返回: (是否合规, 错误消息)
        """
        if not name:
            return False, "名称不能为空"

        if len(name) < 2:
            return False, "名称长度不能少于2个字符"

        if len(name) > 50:
            return False, "名称长度不能超过50个字符"

        # 检查是否包含违规词
        has_bad, bad_words = cls.has_bad_word(name)
        if has_bad:
            return False, f"名称包含违规词: {', '.join(bad_words)}"

        # 检查是否只包含合法字符（中文、英文、数字）
        if not re.match(r'^[\u4e00-\u9fa5a-zA-Z0-9]+$', name):
            return False, "名称只能包含中文、英文和数字"

        return True, "验证通过"

    @classmethod
    def check_template_name(cls, name: str) -> Tuple[bool, str]:
        """
        检查模板名称是否合规
        """
        if not name:
            return False, "模板名称不能为空"

        if len(name) < 2:
            return False, "模板名称长度不能少于2个字符"

        if len(name) > 100:
            return False, "模板名称长度不能超过100个字符"

        # 检查是否包含违规词
        has_bad, bad_words = cls.has_bad_word(name)
        if has_bad:
            return False, f"模板名称包含违规词: {', '.join(bad_words)}"

        return True, "验证通过"

    @classmethod
    def check_template_content(cls, content: str) -> Tuple[bool, str]:
        """
        检查模板内容是否合规（可选功能）
        """
        if not content:
            return False, "模板内容不能为空"

        if len(content) > 5000:
            return False, "模板内容长度不能超过5000个字符"

        # 检查是否包含违规词
        has_bad, bad_words = cls.has_bad_word(content)
        if has_bad:
            return False, f"模板内容包含违规词: {', '.join(bad_words[:5])}..."

        return True, "验证通过"


# 导出便捷函数
def validate_safename(name: str) -> Tuple[bool, str]:
    """验证名称（便捷函数）"""
    return BadWordsFilter.validate_name(name)


def has_bad_words(text: str) -> Tuple[bool, List[str]]:
    """检查违规词（便捷函数）"""
    return BadWordsFilter.has_bad_word(text)


def filter_bad_words(text: str) -> str:
    """过滤违规词（便捷函数）"""
    return BadWordsFilter.filter_text(text)
