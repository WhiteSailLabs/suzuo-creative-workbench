import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import * as api from '../lib/api'
import { SustainabilityPanel } from './SustainabilityPanel'

afterEach(() => { cleanup(); vi.restoreAllMocks() })
const material = (id: string, name: string, sources: { title: string; url: string }[] = []) => ({ id, name, category: '类别' + name, recyclability: '可回收' + name, process: ['切割', '螺栓连接'], limits: '限制' + name, cost_level: '中', sources })
const report: api.SustainabilityReport = {
  project_id: 'prj_yitong_display', updated: '2026-11-29', demo: true, note: '演示占位说明', warnings: [],
  materials: [material('al', '再生铝', [{ title: '来源A', url: 'https://example.org/a' }]), material('bb', '竹集成材')],
  components: [
    { id: 'frame', name: '中岛框架', function: '承重', load: '承重', baseline: { material: '中纤板', issue: '难回收' }, recommend: 'al', candidates: [
      { material_id: 'al', material_name: '再生铝', verdict: 'feasible', verdict_label: '可行', reason: '可拆装复用', material: material('al', '再生铝', [{ title: '来源A', url: 'https://example.org/a' }]) },
      { material_id: 'bb', material_name: '竹集成材', verdict: 'not_recommended', verdict_label: '不建议', reason: '承重不足', material: material('bb', '竹集成材') },
    ] },
    { id: 'screen', name: '花窗背板', function: '框景', load: '自重', baseline: {}, recommend: 'bb', candidates: [
      { material_id: 'bb', material_name: '竹集成材', verdict: 'conditional', verdict_label: '有条件可行', reason: '需防潮', material: material('bb', '竹集成材') },
    ] },
  ],
  bom: [{ component_id: 'frame', component: '中岛框架', material_id: 'al', material: '再生铝', category: '金属', recyclability: '可回炉', cost_level: '中', verdict: 'feasible', verdict_label: '可行', replaces: '中纤板', quantity: '', eco_note: '' }],
  construction: [{ component_id: 'frame', component: '中岛框架', function: '承重', load: '承重', material: '再生铝', fabrication: ['切割'], connections: ['螺栓连接'], assembly: '可拆装（螺栓连接）', limits: '需表面处理', reason: '可拆装复用' }],
}

it('shows components, candidate comparison, reasons and sources', async () => {
  vi.spyOn(api, 'getSustainability').mockResolvedValue(report)
  render(<SustainabilityPanel projectId="prj_yitong_display" />)
  expect(await screen.findByText('可拆装复用')).toBeInTheDocument()
  expect(api.getSustainability).toHaveBeenCalledWith('prj_yitong_display')
  expect(screen.getByRole('note')).toHaveTextContent('演示占位说明')
  expect(screen.getByText('承重不足')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: '来源A' })).toHaveAttribute('href', 'https://example.org/a')
  expect(screen.getByText('暂无来源')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: /花窗背板/ }))
  expect(screen.getByText('需防潮')).toBeInTheDocument()
  expect(screen.getByText('有条件可行')).toBeInTheDocument()
})

it('switches to BOM and construction views and offers downloads', async () => {
  vi.spyOn(api, 'getSustainability').mockResolvedValue(report)
  render(<SustainabilityPanel projectId="prj_yitong_display" />)
  await screen.findByText('可拆装复用')
  expect(screen.getByRole('link', { name: '导出 Markdown' })).toHaveAttribute('href', '/api/workbench/projects/prj_yitong_display/sustainability/export?format=md')
  expect(screen.getByRole('link', { name: '导出 JSON' })).toHaveAttribute('href', '/api/workbench/projects/prj_yitong_display/sustainability/export?format=json')
  fireEvent.click(screen.getByRole('tab', { name: '材料清单' }))
  expect(screen.getByRole('table')).toHaveTextContent('中纤板')
  fireEvent.click(screen.getByRole('tab', { name: '施工说明' }))
  expect(screen.getByText('可拆装（螺栓连接）')).toBeInTheDocument()
  expect(screen.getByText('螺栓连接')).toBeInTheDocument()
})

it('shows an error when the dataset is unavailable', async () => {
  vi.spyOn(api, 'getSustainability').mockRejectedValue(new Error('该项目暂无可持续材料与施工数据'))
  render(<SustainabilityPanel projectId="prj_suzhou_incense" />)
  expect(await screen.findByRole('alert')).toHaveTextContent('该项目暂无可持续材料与施工数据')
})
