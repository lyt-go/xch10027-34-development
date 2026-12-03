"""海区复测派单领域服务：复测覆盖工作视图的数据底座。

派单按图幅（预警编号）圈选复测范围，班组领取后到水质监测回填实测；
同一图幅+圈选范围+采样时段只允许一份结果被采用，换图幅版本后旧圈选留痕可查。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


def slot_key(order: dict) -> tuple:
    """覆盖槽位：同一图幅的同一圈选范围在同一采样时段只认一份完成覆盖。"""
    return (
        str(order.get("图幅编号", "")),
        str(order.get("圈选范围", "")),
        str(order.get("采样时段", "")),
    )


def conflict_slots(rows: list[dict]) -> set[tuple]:
    """两张及以上派单圈定同一槽位即为覆盖范围冲突。"""
    claimed: dict[tuple, set] = {}
    for row in rows:
        if row.get("status") != "待领取" or str(row.get("领取班组") or "").strip():
            claimed.setdefault(slot_key(row), set()).add(row.get("派单编号"))
    return {key for key, codes in claimed.items() if len(codes) > 1}


class RetestCoverageService(BaseModuleService):
    MODULE = "retest_coverage"
    ENTITY = "复测派单"
    OPERATION_TERM = "领取派单"
    ACTION_HOLD = None
    LIST_FIELDS = ["派单编号", "图幅编号", "关联海域", "圈选范围", "图幅版本", "采样时段", "领取班组", "备注说明"]
    REQUIRED_FIELDS = ["派单编号", "图幅编号", "圈选范围"]
    STATUS_ORDER = ["待领取", "已领取", "已覆盖", "未采用"]
    ACTION_RULES = {"领取派单": "已领取"}
    NEGATIVE_ACTIONS = []

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        code = str(values.get("派单编号") or "").strip()
        if code and any(str(o.get("派单编号")) == code for o in store.rows(self.MODULE)):
            return None, [f"派单编号已存在：{code}"]
        entry, missing = super()._create_entry(values)
        if entry is not None and str(entry.get("领取班组") or "").strip():
            # 带班组登记即补报领取（如乙班持更正图补报同点）
            entry["status"] = "已领取"
            entry["pending"] = True
        return entry, missing

    def _run_action(self, entry_id: int, action: str, remark: str | None = None) -> tuple[dict[str, Any] | None, str]:
        if action == "领取派单":
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            if entry.get("status") != "待领取":
                holder = entry.get("领取班组") or "未留班组"
                return None, f"派单{entry.get('派单编号')}已为{entry.get('status')}（{holder}），不能重复领取"
            shift = (remark or "").strip()
            if not shift:
                return None, "领取派单需在备注注明领取班组"
            entry["领取班组"] = shift
            entry["status"] = "已领取"
            entry["pending"] = True
            return entry, f"{self.ENTITY}已{action}"
        return super()._run_action(entry_id, action, remark)

    def list_entries(self, *, filters=None, keyword=None, status=None, page=1, size=20):
        items, total = super().list_entries(filters=filters, keyword=keyword, status=status, page=page, size=size)
        conflicts = conflict_slots(store.rows(self.MODULE))
        for item in items:
            item["_conflict"] = slot_key(item) in conflicts
            item["_link_quality"] = item.get("采用样本") or 0
        return items, total
