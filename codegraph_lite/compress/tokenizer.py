"""轻量级token估算器

不依赖外部库，使用启发式规则估算文本的token数量。
适用于各种LLM的token估算（基于GPT-like分词器的近似值）。
"""


class Tokenizer:
    """轻量级token估算器

    基于以下规则估算token数量：
    - 英文单词约1.3个token
    - 中文字符约1.5个token
    - 标点符号约0.5个token
    - 代码中的特殊符号单独计算
    """

    # 常见编程关键字（通常为1个token）
    CODE_KEYWORDS = {
        "def", "class", "import", "from", "return", "if", "else", "elif",
        "for", "while", "try", "except", "finally", "with", "as", "async",
        "await", "yield", "lambda", "pass", "break", "continue", "raise",
        "in", "not", "and", "or", "is", "None", "True", "False", "self",
        "function", "const", "let", "var", "export", "default", "new",
        "this", "super", "extends", "implements", "interface", "type",
        "func", "struct", "impl", "trait", "mod", "use", "pub", "mut",
        "fn", "int", "float", "double", "string", "bool", "void",
        "public", "private", "protected", "static", "final", "abstract",
        "package", "throws", "synchronized",
    }

    @classmethod
    def count_tokens(cls, text: str) -> int:
        """估算文本的token数量

        Args:
            text: 输入文本

        Returns:
            估算的token数量
        """
        if not text:
            return 0

        total = 0
        i = 0
        length = len(text)

        while i < length:
            ch = text[i]

            # 空白字符
            if ch in (" ", "\t", "\r"):
                i += 1
                continue

            # 换行符
            if ch == "\n":
                total += 1
                i += 1
                continue

            # 中文字符（CJK统一汉字范围）
            if "\u4e00" <= ch <= "\u9fff":
                total += 2
                i += 1
                continue

            # 其他CJK字符
            if "\u3000" <= ch <= "\u303f" or "\uff00" <= ch <= "\uffef":
                total += 1
                i += 1
                continue

            # 标识符（字母、数字、下划线）
            if ch.isalpha() or ch == "_":
                j = i + 1
                while j < length and (text[j].isalnum() or text[j] == "_"):
                    j += 1
                word = text[i:j]

                # 关键字通常为1个token
                if word in cls.CODE_KEYWORDS:
                    total += 1
                elif word.isupper() and len(word) > 1:
                    # 大写缩写（如HTTP, URL）每个字母约0.5 token
                    total += max(1, int(len(word) * 0.7))
                else:
                    # 普通标识符：短词1 token，长词按字符估算
                    total += max(1, len(word) // 4 + 1)
                i = j
                continue

            # 数字
            if ch.isdigit():
                j = i + 1
                while j < length and (text[j].isdigit() or text[j] == "."):
                    j += 1
                total += max(1, (j - i) // 3 + 1)
                i = j
                continue

            # 字符串字面量
            if ch in ('"', "'", "`"):
                quote = ch
                j = i + 1
                while j < length and text[j] != quote:
                    if text[j] == "\\":
                        j += 2
                    else:
                        j += 1
                if j < length:
                    j += 1
                # 字符串内容按字符估算
                str_content = text[i + 1:j - 1] if j > i + 1 else ""
                total += max(1, len(str_content) // 4 + 2)
                i = j
                continue

            # 注释
            if ch == "#":
                # 单行注释
                j = text.find("\n", i)
                if j == -1:
                    j = length
                comment_text = text[i + 1:j].strip()
                total += cls.count_tokens(comment_text) + 1
                i = j
                continue

            if ch == "/" and i + 1 < length:
                if text[i + 1] == "/":
                    # 单行注释
                    j = text.find("\n", i)
                    if j == -1:
                        j = length
                    comment_text = text[i + 2:j].strip()
                    total += cls.count_tokens(comment_text) + 1
                    i = j
                    continue
                elif text[i + 1] == "*":
                    # 多行注释
                    j = text.find("*/", i + 2)
                    if j == -1:
                        j = length
                    else:
                        j += 2
                    comment_text = text[i + 2:j - 2].strip()
                    total += cls.count_tokens(comment_text) + 2
                    i = j
                    continue

            # 运算符和标点
            total += 1
            i += 1

        return total

    @classmethod
    def count_tokens_approx(cls, text: str) -> int:
        """快速近似估算token数量（更简单但更快）

        经验公式：token数约为字符数除以4

        Args:
            text: 输入文本

        Returns:
            近似token数量
        """
        if not text:
            return 0
        return max(1, len(text) // 4)
