
"""兼容 OpenAI Chat Completions 格式的模型服务调用封装，支持普通及 SSE 流式输出。"""

import json
import re
from collections.abc import AsyncIterator

import httpx

from .config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    LLM_PROVIDER,
    LLM_TIMEOUT,
    SYSTEM_PROMPT,
)


class LLMConfigError(Exception):
    """模型服务配置错误。"""


class LLMRequestError(Exception):
    """模型服务请求错误。"""


def _build_messages(
    history: list[dict[str, str]],
    user_content: str,
    system_context: str = "",
) -> list[dict[str, str]]:
    system_content = SYSTEM_PROMPT

    if system_context:
        system_content += "\n\n" + system_context

    messages = [
        {"role": "system", "content": system_content}
    ]

    messages.extend(history)
    messages.append(
        {"role": "user", "content": user_content}
    )

    return messages


def _headers() -> dict[str, str]:
    if not LLM_API_KEY:
        raise LLMConfigError(
            "尚未配置模型 API Key。"
            "请在 backend/.env 中填写 LLM_API_KEY。"
        )

    return {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }


def _error_message(status_code: int, body: str) -> str:
    try:
        error_data = json.loads(body)

        error_info = (
            error_data.get("error")
            if isinstance(error_data, dict)
            else None
        )

        if isinstance(error_info, dict):
            detail = (
                error_info.get("message")
                or error_info.get("code")
            )
        elif isinstance(error_info, str):
            detail = error_info
        else:
            detail = None

    except (ValueError, TypeError):
        detail = None

    return (
        f"模型服务返回错误（HTTP {status_code}）："
        f"{detail or f'{LLM_PROVIDER} 服务暂时无法处理请求'}"
    )


# ============================================================
# HTML 标签清理与 Markdown 格式转换
# ============================================================

def _clean_html_fragment(content: str) -> str:
    """
    清理常见 HTML 标签，将它们转换为 Markdown 或普通文本。
    不负责保护代码块，由上层流式清理器处理。
    """

    if not content:
        return ""

    # 1. HTML 换行标签
    content = re.sub(
        r"<br\s*/?>",
        "\n",
        content,
        flags=re.IGNORECASE,
    )

    # 2. 段落标签
    content = re.sub(
        r"<p(?:\s[^>]*)?>",
        "\n\n",
        content,
        flags=re.IGNORECASE,
    )
    content = re.sub(
        r"</p\s*>",
        "\n\n",
        content,
        flags=re.IGNORECASE,
    )

    # 3. 标题标签转换为 Markdown 标题
    for level in range(1, 7):
        content = re.sub(
            rf"<h{level}(?:\s[^>]*)?>",
            "\n" + "#" * level + " ",
            content,
            flags=re.IGNORECASE,
        )
        content = re.sub(
            rf"</h{level}\s*>",
            "\n",
            content,
            flags=re.IGNORECASE,
        )

    # 4. 列表标签转换为 Markdown 无序列表
    content = re.sub(
        r"<li(?:\s[^>]*)?>",
        "\n- ",
        content,
        flags=re.IGNORECASE,
    )
    content = re.sub(
        r"</li\s*>",
        "\n",
        content,
        flags=re.IGNORECASE,
    )

    # 5. 强调标签转换为 Markdown 加粗和斜体
    content = re.sub(
        r"<(?:strong|b)(?:\s[^>]*)?>",
        "**",
        content,
        flags=re.IGNORECASE,
    )
    content = re.sub(
        r"</(?:strong|b)\s*>",
        "**",
        content,
        flags=re.IGNORECASE,
    )

    content = re.sub(
        r"<(?:em|i)(?:\s[^>]*)?>",
        "*",
        content,
        flags=re.IGNORECASE,
    )
    content = re.sub(
        r"</(?:em|i)\s*>",
        "*",
        content,
        flags=re.IGNORECASE,
    )

    # 6. 引用标签转换为 Markdown 引用
    content = re.sub(
        r"<blockquote(?:\s[^>]*)?>",
        "\n> ",
        content,
        flags=re.IGNORECASE,
    )
    content = re.sub(
        r"</blockquote\s*>",
        "\n",
        content,
        flags=re.IGNORECASE,
    )

    # 7. 表格中的单元格转换为分隔文本
    content = re.sub(
        r"<tr(?:\s[^>]*)?>",
        "\n",
        content,
        flags=re.IGNORECASE,
    )
    content = re.sub(
        r"</tr\s*>",
        "\n",
        content,
        flags=re.IGNORECASE,
    )

    content = re.sub(
        r"<t[dh](?:\s[^>]*)?>",
        " | ",
        content,
        flags=re.IGNORECASE,
    )

    # 8. 去掉列表、表格及其他容器标签
    content = re.sub(
        r"</?(?:ul|ol|table|thead|tbody|tfoot|"
        r"div|span|section|article|header|footer)"
        r"(?:\s[^>]*)?>",
        "\n",
        content,
        flags=re.IGNORECASE,
    )

    # 9. 清理其他常见 HTML 标签
    # 仅匹配常规 HTML 标签名，避免误删 <user_id> 这类参数占位符。
    content = re.sub(
        r"</?[A-Za-z][A-Za-z0-9-]*"
        r"(?:\s+[^<>]*?)?\s*/?>",
        "",
        content,
    )

    # 10. 规范列表项之间的空行
    content = re.sub(
        r"\n{2,}(- )",
        r"\n\1",
        content,
    )

    # 11. 清理过多空行
    content = re.sub(
        r"\n{3,}",
        "\n\n",
        content,
    )

    return content


class _StreamingMarkdownCleaner:
    """
    流式 Markdown 清理器。

    按完整文本行处理，避免 HTML 标签刚好被模型拆分到
    不同 SSE 数据片段时，出现不完整标签清理错误。

    同时保护 Markdown 围栏代码块中的 HTML 示例。
    """

    def __init__(self):
        self.buffer = ""
        self.in_code_fence = False
        self.fence_char = ""
        self.fence_length = 0

    def _process_line(self, line: str) -> str:
        line_without_newline = line.rstrip("\r\n")

        fence_match = re.match(
            r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$",
            line_without_newline,
        )

        # 当前处于代码块内部
        if self.in_code_fence:
            if fence_match:
                marker = fence_match.group(1)
                remainder = fence_match.group(2)

                is_closing_fence = (
                    marker[0] == self.fence_char
                    and len(marker) >= self.fence_length
                    and not remainder.strip()
                )

                if is_closing_fence:
                    self.in_code_fence = False
                    self.fence_char = ""
                    self.fence_length = 0

            # 代码块内部不修改任何内容
            return line

        # 检测代码块开始标记
        if fence_match:
            marker = fence_match.group(1)

            self.in_code_fence = True
            self.fence_char = marker[0]
            self.fence_length = len(marker)

            return line

        # 普通 Markdown 内容执行 HTML 清理
        return _clean_html_fragment(line)

    def feed(
        self,
        content: str,
        final: bool = False,
    ) -> str:
        self.buffer += content
        output = []

        # 仅处理完整行，防止跨 SSE 片段的 HTML 标签被拆开。
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split(
                "\n",
                1,
            )

            output.append(
                self._process_line(line + "\n")
            )

        # 模型生成结束，处理最后一段不带换行的内容。
        if final and self.buffer:
            output.append(
                self._process_line(self.buffer)
            )
            self.buffer = ""

        return "".join(output)


def _clean_model_output(content: str) -> str:
    """清理完整模型回答，同时保护 Markdown 代码块。"""

    cleaner = _StreamingMarkdownCleaner()

    cleaned = cleaner.feed(
        content,
        final=True,
    )

    return cleaned.strip()


# ============================================================
# 普通问答
# ============================================================

async def create_answer(
    history: list[dict[str, str]],
    user_content: str,
    system_context: str = "",
) -> str:

    payload = {
        "model": LLM_MODEL,
        "messages": _build_messages(
            history,
            user_content,
            system_context,
        ),
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(
            timeout=LLM_TIMEOUT
        ) as client:

            response = await client.post(
                f"{LLM_BASE_URL}/chat/completions",
                json=payload,
                headers=_headers(),
            )

        if response.status_code >= 400:
            raise LLMRequestError(
                _error_message(
                    response.status_code,
                    response.text,
                )
            )

        data = response.json()

        choices = (
            data.get("choices")
            if isinstance(data, dict)
            else None
        )

        if not isinstance(choices, list) or not choices:
            raise LLMRequestError(
                "模型响应中没有 choices 字段，请检查模型服务返回内容。"
            )

        message = choices[0].get("message", {})

        content = (
            message.get("content")
            if isinstance(message, dict)
            else None
        )

        if not isinstance(content, str) or not content.strip():
            raise LLMRequestError(
                "模型返回内容为空。"
                "请确认所选模型支持 Chat Completions 文本对话。"
            )

        # 普通回答统一执行格式清理
        return _clean_model_output(content)

    except httpx.TimeoutException as exc:
        raise LLMRequestError(
            f"请求 {LLM_PROVIDER} 超时，请稍后重试。"
        ) from exc

    except httpx.RequestError as exc:
        raise LLMRequestError(
            f"无法连接 {LLM_PROVIDER} 服务，请检查网络后重试。"
        ) from exc


# ============================================================
# SSE 流式问答
# ============================================================

async def stream_answer(
    history: list[dict[str, str]],
    user_content: str,
    system_context: str = "",
) -> AsyncIterator[str]:
    """逐段产出经过 HTML 清理的模型文本。"""

    payload = {
        "model": LLM_MODEL,
        "messages": _build_messages(
            history,
            user_content,
            system_context,
        ),
        "stream": True,
    }

    timeout = httpx.Timeout(
        LLM_TIMEOUT,
        connect=20.0,
    )

    cleaner = _StreamingMarkdownCleaner()

    try:
        async with httpx.AsyncClient(
            timeout=timeout
        ) as client:

            async with client.stream(
                "POST",
                f"{LLM_BASE_URL}/chat/completions",
                json=payload,
                headers=_headers(),
            ) as response:

                if response.status_code >= 400:
                    body = await response.aread()

                    raise LLMRequestError(
                        _error_message(
                            response.status_code,
                            body.decode(
                                "utf-8",
                                "replace",
                            ),
                        )
                    )

                async for line in response.aiter_lines():

                    if not line or not line.startswith("data:"):
                        continue

                    data_text = line[5:].strip()

                    if data_text == "[DONE]":
                        break

                    try:
                        data = json.loads(data_text)
                    except json.JSONDecodeError:
                        continue

                    choices = (
                        data.get("choices", [])
                        if isinstance(data, dict)
                        else []
                    )

                    if not choices:
                        continue

                    delta = choices[0].get("delta", {}) or {}
                    piece = delta.get("content")

                    if not isinstance(piece, str) or not piece:
                        continue

                    # 逐行清理，兼容跨 SSE 片段的 HTML 标签
                    cleaned_piece = cleaner.feed(piece)

                    if cleaned_piece:
                        yield cleaned_piece

                # 刷新最后尚未处理的文本
                remaining = cleaner.feed(
                    "",
                    final=True,
                )

                if remaining:
                    yield remaining

    except httpx.TimeoutException as exc:
        raise LLMRequestError(
            f"请求 {LLM_PROVIDER} 超时，请稍后重试。"
        ) from exc

    except httpx.RequestError as exc:
        raise LLMRequestError(
            f"无法连接 {LLM_PROVIDER} 服务，请检查网络后重试。"
        ) from exc
