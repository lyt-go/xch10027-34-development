import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
  loadStationMap,
  loadRedTidePanel,
  loadRetestMaps,
  loadRetestCoverage,
  loadShiftOrders,
} from '@/api/backend-service'
import type { EntryRow, RetestCoverageView, RetestMapSummary, ShiftOrders } from '@/data/types'

export function useWorkbench(moduleKey: string) {
  const meta = moduleMeta(moduleKey)
  const rows = ref<EntryRow[]>([])
  const total = ref(0)
  const errorMessage = ref('')
  const filters = ref<Record<string, string>>({})
  const filterFields = meta.fields.slice(0, 3)
  const showCreate = ref(false)
  const creating = ref(false)
  const createValues = ref<Record<string, string>>({})

  // 跨模块面板数据
  const stationMapData = ref<any>(null)
  const redTideData = ref<any>(null)
  const redTideRisk = ref<string>('low')

  // 复测覆盖工作视图
  const retestMaps = ref<RetestMapSummary[]>([])
  const retestMapId = ref<string>('')
  const retestView = ref<RetestCoverageView | null>(null)

  // 水质工作台当班复测派单
  const shiftName = ref<string>('')
  const shiftOrders = ref<ShiftOrders | null>(null)

  const stats = computed(() => [
    { label: meta.metrics[0], value: total.value },
    { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
    {
      label: meta.metrics[2],
      value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
    },
  ])

  const stationChains = computed(() => {
    if (meta.key !== 'station_register' || !rows.value.length) return []
    const qualityCount = rows.value.reduce((sum, r) => sum + (Number(r._link_quality) || 0), 0)
    const nutrientCount = rows.value.reduce((sum, r) => sum + (Number(r._link_nutrient) || 0), 0)
    const redtideCount = rows.value.reduce((sum, r) => sum + (Number(r._link_redtide) || 0), 0)
    return [
      { label: '水质监测', value: qualityCount + '条', detail: '站点→水质→营养盐→赤潮' },
      { label: '营养盐监测', value: nutrientCount + '条', detail: '营养盐富集化分析' },
      { label: '赤潮预警', value: redtideCount + '条', detail: '赤潮风险等级关联' },
      { label: '站点总数', value: rows.value.length + '个', detail: '运行中/已建站/待建站' },
    ]
  })

  const statusSummary = computed(() =>
    meta.statuses.map((status) => ({
      status,
      count: rows.value.filter((row) => String(row.status) === status).length,
    })),
  )

  function extractCrossLinks(row: EntryRow): string[] {
    const links: string[] = []
    const prefix = '_link_'
    for (const key of Object.keys(row)) {
      if (key.startsWith(prefix) && row[key] !== undefined) {
        const label = key.replace(prefix, '')
        links.push(`${label}: ${row[key]}`)
      }
    }
    return links.length ? links : ['—']
  }

  function resetFilters() {
    filters.value = {}
    void reload()
  }

  async function exportRows() {
    errorMessage.value = ''
    try {
      await downloadEntries(meta.key, filters.value)
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '导出失败'
    }
  }

  function openCreate() {
    createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
    errorMessage.value = ''
    showCreate.value = true
  }

  async function submitCreate() {
    creating.value = true
    errorMessage.value = ''
    try {
      const result = await createEntry(meta.key, createValues.value)
      if (!result.ok) throw new Error(result.message)
      showCreate.value = false
      await reload()
      await loadPanelData()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '登记失败'
    } finally {
      creating.value = false
    }
  }

  async function runAction(action: string, row: EntryRow) {
    errorMessage.value = ''
    try {
      let remark: string | undefined
      if (meta.key === 'retest_coverage' && action === '领取派单') {
        const shift = window.prompt('请输入领取班组（如：甲班）', '')
        if (shift === null) return
        remark = shift.trim()
      }
      const result = await applyAction(meta.key, Number(row.id), action, remark)
      if (!result.ok) throw new Error(result.message)
      await reload()
      await loadPanelData()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '操作失败'
    }
  }

  async function loadRetestView(mapId?: string) {
    if (mapId !== undefined) retestMapId.value = mapId
    if (!retestMapId.value) {
      retestView.value = null
      return
    }
    retestView.value = await loadRetestCoverage(retestMapId.value)
  }

  async function queryShiftOrders() {
    errorMessage.value = ''
    const shift = shiftName.value.trim()
    if (!shift) {
      shiftOrders.value = null
      return
    }
    try {
      shiftOrders.value = await loadShiftOrders(shift)
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '当班派单读取失败'
    }
  }

  async function loadPanelData() {
    if (meta.key === 'station_register') {
      try {
        stationMapData.value = await loadStationMap()
      } catch { /* 面板数据可选加载 */ }
    }
    if (meta.key === 'red_tide_alert') {
      try {
        redTideData.value = await loadRedTidePanel()
        const risk = redTideData.value?.overall_risk
        redTideRisk.value = risk === '高' ? 'high' : risk === '中' ? 'medium' : 'low'
      } catch { /* 面板数据可选加载 */ }
    }
    if (meta.key === 'retest_coverage') {
      try {
        const maps = await loadRetestMaps()
        retestMaps.value = maps?.图幅 ?? []
        if (!retestMapId.value || !retestMaps.value.some((m) => m.图幅编号 === retestMapId.value)) {
          retestMapId.value = retestMaps.value[0]?.图幅编号 ?? ''
        }
        await loadRetestView()
      } catch { /* 面板数据可选加载 */ }
    }
  }

  let requestNumber = 0
  async function reload() {
    const current = ++requestNumber
    errorMessage.value = ''
    try {
      const payload = await listEntries(meta.key, filters.value)
      if (current !== requestNumber) return
      rows.value = payload.items
      total.value = payload.total
    } catch (error) {
      if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
    }
  }

  onMounted(() => {
    reload()
    loadPanelData()
  })

  return {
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
  }
}