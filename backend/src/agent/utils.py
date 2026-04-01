import json
import os
import re
from typing import Any, Dict, Iterable, List, Tuple
from langchain_core.messages import AnyMessage, AIMessage, HumanMessage


def get_research_topic(messages: List[AnyMessage]) -> str:
    """
    从消息列表中提取研究主题（用于提示词上下文）。
    """
    # 如果存在多轮历史，则将 Human/AI 消息拼接为可读文本
    if len(messages) == 1:
        research_topic = messages[-1].content
    else:
        research_topic = ""
        for message in messages:
            if isinstance(message, HumanMessage):
                research_topic += f"用户: {message.content}\n"
            elif isinstance(message, AIMessage):
                research_topic += f"助手: {message.content}\n"
    return research_topic


def require_env_var(name: str) -> str:
    """
    读取必需的环境变量。

    参数：
        name: 环境变量名。

    返回：
        环境变量值。

    异常：
        ValueError: 环境变量缺失或为空时抛出。
    """
    value = os.getenv(name)
    if value is None or value.strip() == "":
        raise ValueError(f"{name} 未设置")
    return value


def parse_json_from_text(text: str) -> Dict[str, Any]:
    """
    从文本响应中解析内嵌的 JSON 对象。

    参数：
        text: 可能包含 JSON 对象的文本内容。

    返回：
        解析后的 JSON 字典。

    异常：
        ValueError: 无法从输入文本解析出 JSON 对象时抛出。
    """
    if text is None:
        raise ValueError("未提供用于 JSON 解析的文本")

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("文本中未找到 JSON 对象")

    candidate = match.group(0)
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as e:
        raise ValueError("无法从文本中解析 JSON 对象") from e
    if not isinstance(parsed, dict):
        raise ValueError("解析结果不是 JSON 对象（dict）")
    return parsed


def resolve_urls(urls_to_resolve: Iterable[Any], id: int) -> Dict[str, str]:
    """
    将长来源 URL 映射为稳定的短占位 URL。

    该映射是确定性的：按首次出现顺序去重，以便在多次运行中保持短链接索引稳定。

    参数：
        urls_to_resolve: URL 字符串列表，或带有 `.web.uri` 属性的对象列表。
        id: 用于为短链接命名空间隔离的数字标识。

    返回：
        原始 URL 到短占位 URL 的映射字典（去重后）。
    """
    prefix = "https://sources.local/id/"

    urls: List[str] = []
    for item in urls_to_resolve:
        if isinstance(item, str):
            urls.append(item)
            continue
        try:
            urls.append(item.web.uri)
        except AttributeError:
            continue

    # 为每个唯一 URL 按首次出现顺序分配稳定索引
    resolved_map: Dict[str, str] = {}
    for url in urls:
        if url not in resolved_map:
            resolved_map[url] = f"{prefix}{id}-{len(resolved_map)}"

    return resolved_map


def tavily_results_to_research_text(
    results: List[Dict[str, Any]],
    id: int,
) -> Tuple[str, List[Dict[str, str]]]:
    """
    将 Tavily 搜索结果转换为带来源的 Markdown 研究材料。

    参数：
        results: Tavily 返回的 `results` 列表元素（至少包含 `title`/`url`/`content`）。
        id: 用于为短链接命名空间隔离的数字标识。

    返回：
        A tuple of:
        - research_text: 使用短链接嵌入来源的 Markdown 文本。
        - sources: 来源对象列表（包含 `label`/`short_url`/`value`）。
    """
    urls = [r.get("url") for r in results if r.get("url")]
    resolved_urls = resolve_urls(urls, id=id)

    sources: List[Dict[str, str]] = []
    seen_urls: set[str] = set()
    for r in results:
        url = r.get("url")
        title = (r.get("title") or "source").strip()
        if not url or url not in resolved_urls:
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        sources.append(
            {"label": title, "short_url": resolved_urls[url], "value": url}
        )

    lines: List[str] = []
    for r in results:
        url = r.get("url")
        if not url or url not in resolved_urls:
            continue
        title = (r.get("title") or "source").strip()
        content = (r.get("content") or "").strip()
        if content:
            lines.append(f"- {content} [{title}]({resolved_urls[url]})")
        else:
            lines.append(f"- [{title}]({resolved_urls[url]})")

    return "\n".join(lines), sources


def expand_short_urls(
    text: str,
    sources: List[Dict[str, str]],
) -> Tuple[str, List[Dict[str, str]]]:
    """
    将文本中的短占位 URL 替换为其原始 URL。

    参数：
        text: 包含短占位 URL 的文本。
        sources: 来源对象列表（包含 `short_url` 与 `value`）。

    返回：
        A tuple of:
        - expanded_text: 将短链接替换为完整链接后的文本。
        - used_sources: 在输入文本中实际被引用到的来源对象列表。
    """
    expanded_text = text
    used_sources: List[Dict[str, str]] = []

    for source in sources:
        short_url = source.get("short_url")
        value = source.get("value")
        if not short_url or not value:
            continue
        if short_url in expanded_text:
            expanded_text = expanded_text.replace(short_url, value)
            used_sources.append(source)

    return expanded_text, used_sources


def insert_citation_markers(text, citations_list):
    """
    根据起止索引在文本中插入引用标记。

    参数：
        text (str): 原始文本。
        citations_list (list): 引用信息列表。每个元素为字典，包含：
            - 'start_index': 引用片段起始索引
            - 'end_index': 引用片段结束索引
            - 'segments': 用于拼接引用链接的片段列表（label/short_url）

    返回：
        str: 插入引用标记后的文本。
    """
    # 按 end_index 倒序排序；若 end_index 相同则按 start_index 倒序。
    # 这样从尾部开始插入，不会影响仍待处理的更早位置的索引。
    sorted_citations = sorted(
        citations_list, key=lambda c: (c["end_index"], c["start_index"]), reverse=True
    )

    modified_text = text
    for citation_info in sorted_citations:
        # 索引基于“原始文本”；因为从尾部迭代插入，所以对已处理部分不会产生偏移影响。
        end_idx = citation_info["end_index"]
        marker_to_insert = ""
        for segment in citation_info["segments"]:
            marker_to_insert += f" [{segment['label']}]({segment['short_url']})"
        # 在原始 end_idx 位置插入引用标记
        modified_text = (
            modified_text[:end_idx] + marker_to_insert + modified_text[end_idx:]
        )

    return modified_text


def get_citations(response, resolved_urls_map):
    """
    从模型响应中提取并格式化引用信息。

    该函数处理响应中的 grounding metadata，构造引用对象列表。每个引用对象包含其对应文本片段
    的起止索引，以及支持该片段的来源链接信息。

    参数：
        response: 模型响应对象，预期包含 `candidates[0].grounding_metadata` 等结构。
        resolved_urls_map: chunk 的原始 URI 到短占位 URL 的映射。

    返回：
        list: 引用字典列表。每个引用包含：
            - "start_index" (int): 引用片段起始字符索引；缺省时为 0
            - "end_index" (int): 引用片段结束索引（不包含该位置）
            - "segments" (list[dict]): 来源片段列表（label/short_url/value）

        若无有效 candidates 或 grounding_supports，或缺少必要数据，则返回空列表。
    """
    citations = []

    # 确保 response 及必要的嵌套结构存在
    if not response or not response.candidates:
        return citations

    candidate = response.candidates[0]
    if (
        not hasattr(candidate, "grounding_metadata")
        or not candidate.grounding_metadata
        or not hasattr(candidate.grounding_metadata, "grounding_supports")
    ):
        return citations

    for support in candidate.grounding_metadata.grounding_supports:
        citation = {}

        # 确保 segment 信息存在
        if not hasattr(support, "segment") or support.segment is None:
            continue

        start_index = (
            support.segment.start_index
            if support.segment.start_index is not None
            else 0
        )

        # end_index 缺失将无法形成有效片段
        if support.segment.end_index is None:
            continue

        # 这里按“右开区间”使用 end_index（用于切片/范围判断）
        citation["start_index"] = start_index
        citation["end_index"] = support.segment.end_index

        citation["segments"] = []
        if (
            hasattr(support, "grounding_chunk_indices")
            and support.grounding_chunk_indices
        ):
            for ind in support.grounding_chunk_indices:
                try:
                    chunk = candidate.grounding_metadata.grounding_chunks[ind]
                    resolved_url = resolved_urls_map.get(chunk.web.uri, None)
                    citation["segments"].append(
                        {
                            "label": chunk.web.title.split(".")[:-1][0],
                            "short_url": resolved_url,
                            "value": chunk.web.uri,
                        }
                    )
                except (IndexError, AttributeError, NameError):
                    pass
        citations.append(citation)
    return citations
