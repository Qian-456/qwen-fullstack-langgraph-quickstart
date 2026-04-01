from typing import List

from pydantic import BaseModel, Field


class SearchQueryList(BaseModel):
    query: List[str] = Field(
        description="用于网页检索（web research）的搜索查询列表。"
    )
    rationale: str = Field(
        description="简要说明这些查询为什么与当前问题相关。"
    )


class Reflection(BaseModel):
    is_sufficient: bool = Field(
        description="现有摘要信息是否足以回答用户问题。"
    )
    knowledge_gap: str = Field(
        description="仍缺失或需要澄清的信息描述。"
    )
    follow_up_queries: List[str] = Field(
        description="用于补齐信息缺口的后续检索查询列表。"
    )
