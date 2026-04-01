import os
from pydantic import BaseModel, Field
from typing import Any, Optional

from langchain_core.runnables import RunnableConfig


class Configuration(BaseModel):
    """Agent 的配置项集合。"""

    query_generator_model: str = Field(
        default="qwen-flash",
        description="用于生成搜索查询（query generation）的模型名称。",
    )

    reflection_model: str = Field(
        default="qwen-plus",
        description="用于反思（reflection）的模型名称。",
    )

    answer_model: str = Field(
        default="qwen-max",
        description="用于最终回答（answer）的模型名称。",
    )

    number_of_initial_queries: int = Field(
        default=3,
        description="初始需要生成的搜索查询数量。",
    )

    query_recent_history_messages: int = Field(
        default=6,
        description="生成搜索查询时纳入的最近 Human/AI 消息条数。",
    )

    max_research_loops: int = Field(
        default=2,
        description="研究流程允许的最大循环轮数。",
    )

    @classmethod
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "Configuration":
        """从 RunnableConfig 构建 Configuration 实例。"""
        configurable = (
            config["configurable"] if config and "configurable" in config else {}
        )

        # 从环境变量或 RunnableConfig 中读取原始值
        raw_values: dict[str, Any] = {
            name: os.environ.get(name.upper(), configurable.get(name))
            for name in cls.model_fields.keys()
        }

        # 过滤掉 None 值
        values = {k: v for k, v in raw_values.items() if v is not None}

        return cls(**values)
