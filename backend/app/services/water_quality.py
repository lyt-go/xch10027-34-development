"""水质监测领域服务：链接站点登记和营养盐监测，为赤潮预警提供水质基础数据。

复测回填：登记或回填时若关联了海区复测派单，实测必须落在派单确认的海区与采样时段，
邻海区同藻种记录不能替代验收；同一图幅同一圈选范围同一时段只有一份实测计为完成覆盖。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.cross_module import CrossModule
from app.services.retest_coverage import slot_key
from app.store import store


def _within_window(moment: str, window: str) -> bool:
    """采样时段形如「2026-12-03 08:00-12:00」：实测日期须一致，时刻（若有）须落在时段内。"""
    window = window.strip()
    if not window:
        return True
    moment = moment.strip()
    if not moment:
        return False
    day = window.split()[0]
    if not moment.startswith(day):
        return False
    parts = window.split()
    if len(parts) < 2 or "-" not in parts[1]:
        return True
    start, _, end = parts[1].partition("-")
    hm = moment[len(day):].strip()
    if not hm:
        return True
    return start <= hm[:5] <= end


class WaterQualityService(BaseModuleService):
    MODULE = "water_quality"
    ENTITY = "水质数据"
    OPERATION_TERM = "采集数据"
    ACTION_HOLD = None
    LIST_FIELDS = ["监测站点", "水温读数", "盐度读数", "溶解氧", "pH值", "浊度", "监测时间", "关联派单", "备注说明"]
    REQUIRED_FIELDS = ["监测站点", "水温读数", "盐度读数"]
    STATUS_ORDER = ["待采集", "已采集", "已上传", "异常数据"]
    ACTION_RULES = {"采集数据": "已采集", "上传数据": "已上传", "标记异常": "异常数据"}
    NEGATIVE_ACTIONS = []

    def create_entry(self, values):
        if str(values.get("关联派单") or "").strip():
            # 回填要同事务更新复测派单，避免两张库表各写一半
            with store.edit_many([self.MODULE, "retest_coverage"]):
                return self._create_entry(values)
        return super().create_entry(values)

    def _create_entry(self, values):
        entry, missing = super()._create_entry(values)
        if entry is not None and str(entry.get("关联派单") or "").strip():
            self._backfill_retest(entry)
        return entry, missing

    def run_action(self, entry_id: int, action: str, remark: str | None = None):
        if action == "回填复测":
            with store.edit_many([self.MODULE, "retest_coverage"]):
                return self._run_action(entry_id, action, remark)
        return super().run_action(entry_id, action, remark)

    def _run_action(self, entry_id: int, action: str, remark: str | None = None):
        if action == "回填复测":
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            if not str(entry.get("关联派单") or "").strip():
                return None, "该水质数据未关联复测派单，无法回填"
            if entry.get("复测采用") == "被采用":
                return None, "该实测已被采用，无需重复回填"
            order = self._backfill_retest(entry)
            if order is None:
                return None, entry.get("验收说明", "回填未通过验收")
            return entry, f"水质数据已回填复测派单{order.get('派单编号')}并计为完成覆盖"
        return super()._run_action(entry_id, action, remark)

    def _backfill_retest(self, entry: dict):
        """按关联派单验收实测：海区与采样时段必须落在派单确认范围。"""
        code = str(entry.get("关联派单") or "").strip()
        orders = store.rows("retest_coverage")
        order = next(
            (o for o in orders if str(o.get("派单编号")) == code or str(o.get("id")) == code),
            None,
        )
        if order is None:
            entry["复测采用"] = "未采用"
            entry["验收说明"] = f"未找到海区复测派单：{code}"
            return None
        if order.get("status") == "待领取":
            entry["复测采用"] = "未采用"
            entry["验收说明"] = f"派单{order.get('派单编号')}尚未领取，须由当班领取后再回填"
            return None
        if order.get("status") in ("已覆盖", "未采用"):
            entry["复测采用"] = "未采用"
            entry["验收说明"] = "同一时段已有一份结果计为完成覆盖，本份不计入"
            return None
        area = str(order.get("关联海域") or "")
        station = str(entry.get("监测站点") or "")
        if area and area not in station:
            entry["复测采用"] = "未采用"
            entry["验收说明"] = f"复测须落在派单确认海区（{area}），邻海区同藻种记录不能替代验收"
            return None
        if not _within_window(str(entry.get("监测时间") or ""), str(order.get("采样时段") or "")):
            entry["复测采用"] = "未采用"
            entry["验收说明"] = f"监测时间须落在派单采样时段（{order.get('采样时段')}）内"
            return None
        key = slot_key(order)
        slot_taken = any(
            o is not order and o.get("status") == "已覆盖" and slot_key(o) == key
            for o in orders
        )
        if slot_taken:
            order["status"] = "未采用"
            order["pending"] = False
            entry["复测采用"] = "未采用"
            entry["验收说明"] = "同一时段已有一份结果计为完成覆盖，本派单改判未采用"
            return None
        order["status"] = "已覆盖"
        order["pending"] = False
        order["采用样本"] = entry.get("id")
        order["采用者"] = order.get("领取班组", "")
        entry["复测采用"] = "被采用"
        entry["验收说明"] = f"计入{order.get('图幅编号')}{order.get('圈选范围')}完成覆盖"
        return order

    def list_entries(self, *, filters=None, keyword=None, status=None, page=1, size=20):
        items, total = super().list_entries(filters=filters, keyword=keyword, status=status, page=page, size=size)
        orders = store.rows("retest_coverage")
        for item in items:
            station_name = item.get("监测站点", "")
            nutrients = CrossModule.nutrients_by_station(store, station_name)
            stations = [s for s in CrossModule.stations(store) if s.get("站点名称") == station_name]
            item["_link_nutrient"] = len(nutrients)
            item["_link_station"] = stations[0].get("status", "未知") if stations else "未登记"
            item["_station_active"] = any(s.get("status") == "运行中" for s in stations)
            code = str(item.get("关联派单") or "").strip()
            if code:
                order = next(
                    (o for o in orders if str(o.get("派单编号")) == code or str(o.get("id")) == code),
                    None,
                )
                item["_link_retest"] = f"{order.get('status')}·{item.get('复测采用') or '待验收'}" if order else "派单未找到"
        return items, total

    def cross_module_snapshot(self) -> dict:
        rows = store.rows(self.MODULE)
        all_stations = CrossModule.stations(store, active_only=True)
        quality_dist = {}
        for s in all_stations:
            name = s.get("站点名称", "")
            quality_dist[name] = len(CrossModule.water_quality_by_station(store, name))
        return {
            "total_quality": len(rows),
            "stations_with_data": sum(1 for v in quality_dist.values() if v > 0),
            "station_breakdown": quality_dist,
        }

    def _on_status_change(self, entry_id: int, action: str, target: str) -> None:
        if target == "异常数据":
            entry = store.find(self.MODULE, entry_id)
            if entry:
                station = entry.get("监测站点", "")
                nutrients = CrossModule.nutrients_by_station(store, station)
                for n in nutrients:
                    if n.get("status") not in ("超标预警",):
                        n["status"] = "超标预警"
                        n["abnormal"] = True
