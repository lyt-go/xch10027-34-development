<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>
    <!-- 跨模块数据看板: 仅特定模块展示 -->
    <div v-if="meta.key === 'station_register'" class="dashboard-panel">
      <h3 class="dash-title">海洋监测数据看板</h3>
      <div class="cross-chain-grid">
        <article class="chain-card" v-for="(chain, idx) in stationChains" :key="idx">
          <strong class="chain-label">{{ chain.label }}</strong>
          <span class="chain-value">{{ chain.value }}</span>
          <span class="chain-detail">{{ chain.detail }}</span>
        </article>
      </div>
    </div>
    <!-- 赤潮预警面板 -->
    <div v-if="meta.key === 'red_tide_alert'" class="redtide-panel">
      <h3 class="dash-title">赤潮预警实时状态</h3>
      <div class="redtide-header-bar">
        <div class="risk-badge" :class="redTideRisk">
          <span>总体风险: <strong>{{ redTideRisk === 'high' ? '高' : redTideRisk === 'medium' ? '中' : '低' }}</strong></span>
        </div>
        <span>活跃预警: <strong>{{ redTideData?.active_count ?? 0 }}</strong> / 总数: <strong>{{ redTideData?.total_alerts ?? 0 }}</strong></span>
      </div>
      <div v-if="redTideData?.risk_areas?.length" class="redtide-list">
        <article v-for="(area, idx) in redTideData.risk_areas" :key="idx" class="redtide-card" :class="area.severity === '严重' ? 'severe' : 'warning'">
          <div class="rt-area">
            <strong>{{ area.area }}</strong>
            <span class="rt-severity">{{ area.severity }}</span>
          </div>
          <span>藻种: {{ area.species }} | 密度: {{ area.density }}</span>
          <span>面积: {{ area.area_km2 }} | 持续: {{ area.days }}天</span>
          <span>水质记录: {{ area.quality_records }} | 营养盐: {{ area.nutrient_records }}</span>
        </article>
      </div>
    </div>
    <!-- 复测覆盖工作视图 -->
    <div v-if="meta.key === 'retest_coverage'" class="retest-panel">
      <h3 class="dash-title">复测覆盖工作视图</h3>
      <div class="retest-toolbar">
        <label class="retest-map-picker">
          图幅编号
          <select v-model="retestMapId" data-testid="retest-map-select" @change="loadRetestView()">
            <option v-for="m in retestMaps" :key="m.图幅编号" :value="m.图幅编号">
              {{ m.图幅编号 }}（{{ m.关联海域 }}）
            </option>
          </select>
        </label>
        <template v-if="retestView">
          <span>关联海域：<strong>{{ retestView.关联海域 || '—' }}</strong></span>
          <span>当前图幅：<strong>{{ retestView.当前图幅 || '—' }}</strong></span>
          <span>图幅版本：{{ retestView.图幅版本.join(' / ') || '—' }}</span>
        </template>
      </div>
      <div v-if="retestView" class="retest-grid">
        <section class="retest-block covered">
          <h4>已测范围（采用者 / 水质样本）</h4>
          <ul>
            <li v-for="(c, i) in retestView.已测范围" :key="i">
              <strong>{{ c.圈选范围 }}</strong>（{{ c.图幅版本 }}）
              采用者：{{ c.采用者 || '—' }}｜样本：#{{ c.水质样本 ?? '—' }}｜{{ c.派单编号 }}
            </li>
            <li v-if="!retestView.已测范围.length" class="empty-line">暂无已测范围</li>
          </ul>
        </section>
        <section class="retest-block remaining">
          <h4>余下范围（缺测）</h4>
          <ul>
            <li v-for="(r, i) in retestView.余下范围" :key="i">
              <strong>{{ r.圈选范围 }}</strong>（{{ r.图幅版本 }}）{{ r.status }}｜{{ r.采样时段 }}
            </li>
            <li v-if="!retestView.余下范围.length" class="empty-line">无缺测范围</li>
          </ul>
        </section>
        <section class="retest-block todo">
          <h4>待办派单</h4>
          <ul>
            <li v-for="(t, i) in retestView.待办" :key="i">
              {{ t.派单编号 }}｜{{ t.圈选范围 }}（{{ t.图幅版本 }}）{{ t.status }}<template v-if="t.领取班组">｜{{ t.领取班组 }}</template>
            </li>
            <li v-if="!retestView.待办.length" class="empty-line">无待办派单</li>
          </ul>
        </section>
        <section class="retest-block conflict">
          <h4>覆盖范围冲突</h4>
          <ul>
            <li v-for="(c, i) in retestView.冲突派单" :key="i">
              {{ c.派单编号 }}｜{{ c.圈选范围 }}（{{ c.图幅版本 }}）{{ c.领取班组 || '未领取' }}｜{{ c.status }}
            </li>
            <li v-if="!retestView.冲突派单.length" class="empty-line">无冲突</li>
          </ul>
        </section>
      </div>
      <div v-if="retestView" class="retest-history">
        <h4>历史圈选（旧边界留痕）</h4>
        <table class="data-table">
          <thead>
            <tr>
              <th>派单编号</th><th>图幅版本</th><th>圈选范围</th><th>采样时段</th>
              <th>领取班组</th><th>状态</th><th>采用者</th><th>采用样本</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(h, i) in retestView.历史圈选" :key="i">
              <td>{{ h.派单编号 }}</td>
              <td>{{ h.图幅版本 }}</td>
              <td>{{ h.圈选范围 }}</td>
              <td>{{ h.采样时段 }}</td>
              <td>{{ h.领取班组 || '—' }}</td>
              <td>{{ h.status }}</td>
              <td>{{ h.采用者 || '—' }}</td>
              <td>{{ h.采用样本 ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <!-- 水质监测当班复测派单面板 -->
    <div v-if="meta.key === 'water_quality'" class="retest-panel">
      <h3 class="dash-title">当班海区复测派单</h3>
      <form class="retest-toolbar" @submit.prevent="queryShiftOrders">
        <label class="retest-map-picker">
          班组
          <input v-model="shiftName" data-testid="shift-input" placeholder="如：甲班" />
        </label>
        <button class="btn" data-testid="shift-query" type="submit">查询当班派单</button>
        <span class="hint-text">按当班派单继续领取（复测覆盖视图）或在此登记时填「关联派单」回填</span>
      </form>
      <div v-if="shiftOrders" class="retest-grid">
        <section class="retest-block todo">
          <h4>当班已领取</h4>
          <ul>
            <li v-for="o in shiftOrders.当班派单" :key="o.id">
              {{ o.派单编号 }}｜{{ o.图幅编号 }} {{ o.圈选范围 }}（{{ o.图幅版本 }}）{{ o.status }}<template v-if="o.采用样本">｜样本#{{ o.采用样本 }}</template>
            </li>
            <li v-if="!shiftOrders.当班派单.length" class="empty-line">当班暂无已领取派单</li>
          </ul>
        </section>
        <section class="retest-block remaining">
          <h4>可领取派单</h4>
          <ul>
            <li v-for="o in shiftOrders.可领取" :key="o.id">
              {{ o.派单编号 }}｜{{ o.图幅编号 }} {{ o.圈选范围 }}（{{ o.图幅版本 }}）{{ o.采样时段 }}
            </li>
            <li v-if="!shiftOrders.可领取.length" class="empty-line">暂无可领取派单</li>
          </ul>
        </section>
      </div>
    </div>
    <!-- 站点地图面板 -->
    <div v-if="meta.key === 'station_register'" class="station-map-panel">
      <h3 class="dash-title">监测站点分布地图</h3>
      <div class="station-map-grid">
        <article v-for="station in stationMapData?.stations" :key="station.station_id" class="station-card" :class="station.status === '运行中' ? 'active' : station.status === '已建站' ? 'built' : 'pending'">
          <div class="station-card-head">
            <strong>{{ station.station_name }}</strong>
            <span class="station-status-tag">{{ station.status }}</span>
          </div>
          <span class="station-coords">{{ station.coords || '未设置坐标' }}</span>
          <span>{{ station.sea_area }} | {{ station.station_type }}</span>
          <div class="station-data-grid">
            <span>水质: {{ station.water_quality }}</span>
            <span>营养盐: {{ station.nutrient }}</span>
            <span>海流: {{ station.current }}</span>
            <span>海气: {{ station.meteo }}</span>
            <span>设备: {{ station.equipment }}</span>
            <span>浮游: {{ station.plankton }}</span>
            <span>底栖: {{ station.benthos }}</span>
            <span>沉积: {{ station.sediment }}</span>
          </div>
          <span class="data-complete">数据完备度: {{ station.data_completeness }}</span>
          <span v-if="station.red_tide_risk" class="red-tide-warn">赤潮风险</span>
        </article>
      </div>
    </div>
    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>
    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>
    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form><div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>跨模块链接</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="cross-links-cell"><span class="cross-link-tag" v-for="(link, lk) in extractCrossLinks(row)" :key="String(lk)">{{ link }}</span><span v-if="row._conflict" class="conflict-tag">范围冲突</span></td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 3" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>
    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { useWorkbench } from '@/composables/useWorkbench'

const props = defineProps<{ moduleKey: string }>()

const {
  meta,
  rows,
  total,
  errorMessage,
  filters,
  filterFields,
  showCreate,
  creating,
  createValues,
  stationMapData,
  redTideData,
  redTideRisk,
  retestMaps,
  retestMapId,
  retestView,
  shiftName,
  shiftOrders,
  stats,
  stationChains,
  statusSummary,
  extractCrossLinks,
  resetFilters,
  exportRows,
  openCreate,
  submitCreate,
  runAction,
  loadRetestView,
  queryShiftOrders,
  reload,
} = useWorkbench(props.moduleKey)
</script>

<style scoped>
.dashboard-panel,
.redtide-panel,
.station-map-panel {
  background: linear-gradient(135deg, #e8f4fd 0%, #f0f8ff 100%);
  border: 1px solid #bdd7ee;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
}
.dash-title {
  margin: 0 0 12px;
  font-size: 15px;
  color: #1a5276;
  border-bottom: 2px solid #3498db;
  padding-bottom: 6px;
}
.cross-chain-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 10px;
}
.chain-card {
  background: #fff;
  border-radius: 6px;
  padding: 10px 12px;
  border-left: 3px solid #3498db;
}
.chain-label {
  font-size: 13px;
  color: #555;
}
.chain-value {
  display: block;
  font-size: 20px;
  font-weight: 700;
  color: #1a5276;
  margin: 4px 0;
}
.chain-detail {
  font-size: 11px;
  color: #888;
}
.redtide-header-bar {
  display: flex;
  gap: 16px;
  margin-bottom: 10px;
  align-items: center;
}
.risk-badge {
  padding: 4px 12px;
  border-radius: 4px;
  font-size: 13px;
}
.risk-badge.high { background: #fde8e8; color: #c0392b; border: 1px solid #e74c3c; }
.risk-badge.medium { background: #fef5e7; color: #e67e22; border: 1px solid #f39c12; }
.risk-badge.low { background: #e8f8f0; color: #27ae60; border: 1px solid #2ecc71; }
.redtide-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 8px;
}
.redtide-card {
  background: #fff;
  border-radius: 5px;
  padding: 10px;
  font-size: 12px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.redtide-card.severe { border-left: 3px solid #e74c3c; }
.redtide-card.warning { border-left: 3px solid #f39c12; }
.rt-area { display: flex; justify-content: space-between; }
.rt-severity { font-size: 11px; padding: 1px 6px; border-radius: 3px; }
.severe .rt-severity { background: #fde8e8; color: #c0392b; }
.warning .rt-severity { background: #fef5e7; color: #e67e22; }
.station-map-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
.station-card {
  background: #fff;
  border-radius: 6px;
  padding: 10px;
  font-size: 12px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.station-card.active { border-left: 3px solid #27ae60; }
.station-card.built { border-left: 3px solid #3498db; }
.station-card.pending { border-left: 3px solid #95a5a6; }
.station-card-head { display: flex; justify-content: space-between; align-items: center; }
.station-status-tag {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 3px;
}
.active .station-status-tag { background: #e8f8f0; color: #27ae60; }
.built .station-status-tag { background: #e8f4fd; color: #3498db; }
.pending .station-status-tag { background: #f5f5f5; color: #7f8c8d; }
.station-coords { color: #888; font-size: 11px; }
.station-data-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 2px 6px;
  font-size: 10px;
  color: #666;
}
.data-complete { color: #3498db; font-weight: 600; font-size: 11px; }
.red-tide-warn {
  background: #fde8e8;
  color: #c0392b;
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 10px;
  display: inline-block;
  width: fit-content;
}
.cross-link-tag {
  display: inline-block;
  background: #e8f4fd;
  color: #2980b9;
  font-size: 10px;
  padding: 1px 5px;
  margin: 1px 2px;
  border-radius: 3px;
  white-space: nowrap;
}
.cross-links-cell {
  max-width: 180px;
  overflow: hidden;
}
.cross-links-cell .cross-link-tag {
  display: block;
  margin: 1px 0;
}
.retest-panel {
  background: linear-gradient(135deg, #eef7f0 0%, #f4faf6 100%);
  border: 1px solid #c4e0cf;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
}
.retest-toolbar {
  display: flex;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 12px;
  font-size: 13px;
}
.retest-map-picker {
  display: flex;
  gap: 6px;
  align-items: center;
  font-weight: 600;
  color: #1a5276;
}
.retest-map-picker select,
.retest-map-picker input {
  padding: 4px 8px;
  border: 1px solid #b0cbe8;
  border-radius: 4px;
  font-size: 13px;
}
.hint-text {
  color: #7f8c8d;
  font-size: 12px;
}
.retest-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}
.retest-block {
  background: #fff;
  border-radius: 6px;
  padding: 10px 12px;
  font-size: 12px;
  border-left: 3px solid #95a5a6;
}
.retest-block h4 {
  margin: 0 0 8px;
  font-size: 13px;
  color: #1a5276;
}
.retest-block ul {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.retest-block.covered { border-left-color: #27ae60; }
.retest-block.remaining { border-left-color: #e67e22; }
.retest-block.todo { border-left-color: #3498db; }
.retest-block.conflict { border-left-color: #e74c3c; }
.empty-line { color: #95a5a6; list-style: none; }
.retest-history {
  background: #fff;
  border-radius: 6px;
  padding: 10px 12px;
}
.retest-history h4 {
  margin: 0 0 8px;
  font-size: 13px;
  color: #1a5276;
}
.conflict-tag {
  display: inline-block;
  background: #fde8e8;
  color: #c0392b;
  font-size: 10px;
  padding: 1px 5px;
  margin: 1px 2px;
  border-radius: 3px;
  white-space: nowrap;
}
</style>