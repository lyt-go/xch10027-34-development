"""赤潮预警领域服务：整合水质和营养盐数据，提供赤潮风险等级评估。

确认消散前先核对关联图幅的海区复测派单：只采用实际完成的覆盖范围，
仍有待领取/已领取未覆盖的派单时返回剩余复测项，不予办结。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.cross_module import CrossModule
from app.store import store


class RedTideAlertService(BaseModuleService):
    MODULE = "red_tide_alert"
    ENTITY = "赤潮记录"
    OPERATION_TERM = "上报赤潮"
    ACTION_HOLD = None
    LIST_FIELDS = ["预警编号", "发生海域", "优势藻种", "藻密度", "影响面积", "持续天数", "记录人", "发现日期", "备注说明"]
    REQUIRED_FIELDS = ["发生海域", "优势藻种", "藻密度"]
    STATUS_ORDER = ["已发现", "已上报", "持续中", "已消散"]
    ACTION_RULES = {"上报赤潮": "已上报", "更新状态": "持续中", "确认消散": "已消散"}
    NEGATIVE_ACTIONS = []

    def _run_action(self, entry_id: int, action: str, remark: str | None = None):
        if action == "确认消散":
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            code = str(entry.get("预警编号") or "").strip()
            orders = [o for o in store.rows("retest_coverage") if o.get("图幅编号") == code] if code else []
            remaining = [o for o in orders if o.get("status") in ("待领取", "已领取")]
            if remaining:
                detail = "、".join(
                    f"{o.get('圈选范围')}({o.get('图幅版本')}/{o.get('status')}"
                    + (f"/{o.get('领取班组')}" if o.get("领取班组") else "")
                    + ")"
                    for o in remaining
                )
                return None, f"复测未办妥，剩余复测项：{detail}"
            entry, message = super()._run_action(entry_id, action, remark)
            if entry is not None and orders:
                covered = [o for o in orders if o.get("status") == "已覆盖"]
                adopted = "、".join(
                    f"{o.get('圈选范围')}({o.get('采用者') or o.get('领取班组')})" for o in covered
                ) or "无"
                entry["消散采用范围"] = adopted
                message = f"{message}，采用实际完成范围：{adopted}"
            return entry, message
        return super()._run_action(entry_id, action, remark)

    def list_entries(self, *, filters=None, keyword=None, status=None, page=1, size=20):
        items, total = super().list_entries(filters=filters, keyword=keyword, status=status, page=page, size=size)
        orders = store.rows("retest_coverage")
        for item in items:
            area = item.get("发生海域", "")
            quality = [r for r in store.rows("water_quality") if area in r.get("监测站点", "")]
            nutrient = [r for r in store.rows("nutrient_monitor") if area in r.get("监测站点", "")]
            item["_link_quality"] = len(quality)
            item["_link_nutrient"] = len(nutrient)
            item["_risk_score"] = min(100, len(quality) * 10 + len(nutrient) * 15)
            code = str(item.get("预警编号") or "").strip()
            if code:
                linked = [o for o in orders if o.get("图幅编号") == code]
                covered = sum(1 for o in linked if o.get("status") == "已覆盖")
                item["_link_retest"] = f"{covered}/{len(linked)}" if linked else "未派单"
        return items, total

    def cross_module_snapshot(self) -> dict:
        return CrossModule.red_tide_panel(store)
