"""SPDX-License-Identifier: AGPL-3.0-only

针对输出收敛逻辑的单元测试：确认未知引用被丢弃、字段长度与枚举被夹紧。

运行：python -m pytest apps/conversation-adapter/tests -q
"""

import os
import sys

import pytest

pytest.importorskip("fastapi")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ADAPTER_TOKEN", "")
os.environ.setdefault("MODEL_API_KEY", "")

from app import main as adapter  # noqa: E402


CONVERSATION_CONTEXT = {
    "context": [
        {
            "citation_id": "ctx_1",
            "source_type": "agent_status",
            "source_label": "Agent 状态",
            "untrusted_content": "status=online",
            "repository_deployment_relation": None,
            "repository_basis": None,
        },
        {
            "citation_id": "ctx_repo",
            "source_type": "repository_file",
            "source_label": "README@abc123",
            "untrusted_content": "deploy notes",
            "repository_deployment_relation": "mismatch",
            "repository_basis": "deployment",
        },
    ]
}


def test_unknown_conversation_citations_are_dropped():
    normalize = adapter._conversation_normalizer(CONVERSATION_CONTEXT)
    result = normalize(
        {
            "summary": "摘要",
            "facts": [
                {"statement": "在线", "citation_ids": ["ctx_1"]},
                {"statement": "未知引用", "citation_ids": ["ctx_missing"]},
                {"statement": "仓库未对齐不能当事实", "citation_ids": ["ctx_repo"]},
            ],
            "inferences": [{"statement": "猜测", "confidence": "unknown", "citation_ids": ["ctx_repo"]}],
            "recommendations": [{"action": "核对", "risk": "huge", "citation_ids": ["ctx_1"]}],
            "missing_evidence": ["缺少端口快照"],
        }
    )
    assert [item["statement"] for item in result["facts"]] == ["在线"]
    assert result["inferences"][0]["confidence"] == "medium"
    assert result["recommendations"][0]["risk"] == "medium"
    assert result["recommendations"][0]["requires_confirmation"] is True


def test_empty_model_output_still_produces_summary():
    normalize = adapter._conversation_normalizer(CONVERSATION_CONTEXT)
    result = normalize(
        {"summary": "", "facts": [], "inferences": [], "recommendations": [], "missing_evidence": []}
    )
    assert result["summary"]
    assert result["missing_evidence"]


def test_diagnostic_recommendations_have_no_evidence_ids():
    payload = {
        "evidence": [
            {"evidence_id": "ev_1", "type": "alert_event", "source": "告警", "untrusted_content": "x"}
        ]
    }
    normalize = adapter._diagnostic_normalizer(payload)
    result = normalize(
        {
            "summary": "摘要",
            "facts": [{"statement": "事实", "evidence_ids": ["ev_1", "ev_missing"]}],
            "inferences": [],
            "recommendations": [
                {
                    "action": "查看端口",
                    "risk": "low",
                    "requires_confirmation": True,
                    "prerequisites": ["只读权限"],
                }
            ],
            "missing_evidence": [],
        }
    )
    assert result["facts"][0]["evidence_ids"] == ["ev_1"]
    assert set(result["recommendations"][0]) == {
        "action",
        "risk",
        "requires_confirmation",
        "prerequisites",
    }
