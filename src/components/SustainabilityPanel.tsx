import { useEffect, useState } from 'react'
import { getSustainability, sustainabilityExportUrl, type SustainabilityReport, type SustainabilityVerdict } from '../lib/api'
import './SustainabilityPanel.css'

type View = 'components' | 'bom' | 'construction'
const viewLabels: Record<View, string> = { components: '构件与候选材料', bom: '材料清单', construction: '施工说明' }

function Verdict({ verdict, label }: { verdict: SustainabilityVerdict; label: string }) {
  return <span className={`sustain-verdict verdict-${verdict}`}>{label}</span>
}
const dash = (value?: string | string[]) => (Array.isArray(value) ? value.join('、') : value) || '—'

export function SustainabilityPanel({ projectId }: { projectId: string }) {
  const [report, setReport] = useState<SustainabilityReport | null>(null)
  const [error, setError] = useState('')
  const [view, setView] = useState<View>('components')
  const [componentId, setComponentId] = useState<string | null>(null)
  useEffect(() => {
    let active = true
    setReport(null); setError('')
    getSustainability(projectId).then(data => { if (!active) return; setReport(data); setComponentId(data.components[0]?.id ?? null) }).catch(err => { if (active) setError(err instanceof Error ? err.message : '加载失败') })
    return () => { active = false }
  }, [projectId])
  const component = report?.components.find(item => item.id === componentId)
  return <section className="sustain-panel panel-card" aria-label="可持续材料与施工">
    <header className="sustain-head">
      <div><span className="eyebrow">SUSTAINABLE MATERIALS</span><h3>可持续材料与施工</h3><p>构件 → 候选材料对比 → 结论与理由 → 材料清单与施工说明</p></div>
      {report && <div className="sustain-export"><a href={sustainabilityExportUrl(projectId, 'md')} download>导出 Markdown</a><a href={sustainabilityExportUrl(projectId, 'json')} download>导出 JSON</a></div>}
    </header>
    {error && <p className="sustain-empty" role="alert">{error}</p>}
    {!report && !error && <p className="sustain-empty" role="status">正在读取材料评估…</p>}
    {report && <>
      {report.demo && <p className="sustain-demo" role="note">演示占位数据：{report.note || '结论仅为示意，不可作为采购或施工依据。'}</p>}
      <div className="sustain-meta"><span>数据更新：{report.updated || '未注明'}</span><span>{report.components.length} 个构件 · {report.materials.length} 种材料</span></div>
      <div className="sustain-tabs" role="tablist">{(Object.keys(viewLabels) as View[]).map(key => <button key={key} role="tab" aria-selected={view === key} className={view === key ? 'active' : ''} onClick={() => setView(key)}>{viewLabels[key]}</button>)}</div>
      {view === 'components' && <div className="sustain-split">
        <ul className="sustain-components" aria-label="构件列表">{report.components.map(item => {
          const rec = item.candidates.find(c => c.material_id === item.recommend)
          return <li key={item.id}><button aria-pressed={item.id === componentId} className={item.id === componentId ? 'active' : ''} onClick={() => setComponentId(item.id)}><strong>{item.name}</strong><small>推荐：{rec?.material_name ?? item.recommend ?? '未给出'}</small></button></li>
        })}</ul>
        {component ? <div className="sustain-detail">
          <h4>{component.name}</h4>
          <dl className="sustain-facts"><div><dt>功能</dt><dd>{dash(component.function)}</dd></div><div><dt>荷载</dt><dd>{dash(component.load)}</dd></div><div><dt>原方案</dt><dd>{dash(component.baseline.material)}{component.baseline.issue ? `（${component.baseline.issue}）` : ''}</dd></div></dl>
          <div className="sustain-candidates">{component.candidates.map(c => <article key={c.material_id} className={`sustain-candidate${c.material_id === component.recommend ? ' recommended' : ''}`}>
            <div className="sustain-candidate-head"><strong>{c.material_name}</strong>{c.material_id === component.recommend && <span className="sustain-recommend">推荐</span>}<Verdict verdict={c.verdict} label={c.verdict_label} /></div>
            <p className="sustain-reason">{c.reason || '数据未给出理由'}</p>
            <dl className="sustain-props"><div><dt>类别</dt><dd>{dash(c.material.category)}</dd></div><div><dt>可回收性</dt><dd>{dash(c.material.recyclability)}</dd></div><div><dt>成本档</dt><dd>{dash(c.material.cost_level)}</dd></div><div><dt>工艺</dt><dd>{dash(c.material.process)}</dd></div><div><dt>限制</dt><dd>{dash(c.material.limits)}</dd></div></dl>
            <div className="sustain-sources">{c.material.sources.length ? c.material.sources.map((s, i) => <a key={`${s.url}-${i}`} href={s.url} target="_blank" rel="noreferrer">{s.title || s.url}</a>) : <span>暂无来源</span>}</div>
          </article>)}</div>
        </div> : <p className="sustain-empty">暂无构件数据</p>}
      </div>}
      {view === 'bom' && <div className="sustain-table-wrap"><table className="sustain-table"><thead><tr><th>构件</th><th>推荐材料</th><th>替代原材料</th><th>结论</th><th>可回收性</th><th>成本档</th><th>数量</th></tr></thead><tbody>{report.bom.map(row => <tr key={row.component_id}><td>{row.component}</td><td>{row.material}</td><td>{dash(row.replaces)}</td><td><Verdict verdict={row.verdict} label={row.verdict_label} /></td><td>{dash(row.recyclability)}</td><td>{dash(row.cost_level)}</td><td>{dash(row.quantity)}</td></tr>)}</tbody></table>{!report.bom.length && <p className="sustain-empty">暂无推荐材料</p>}</div>}
      {view === 'construction' && <div className="sustain-construction">{report.construction.map(item => <article key={item.component_id}><h4>{item.component}<small>{item.material}</small></h4><dl className="sustain-props"><div><dt>拆装方式</dt><dd>{item.assembly}</dd></div><div><dt>加工工艺</dt><dd>{dash(item.fabrication)}</dd></div><div><dt>连接方式</dt><dd>{dash(item.connections)}</dd></div><div><dt>限制与注意</dt><dd>{dash(item.limits)}</dd></div><div><dt>选择理由</dt><dd>{dash(item.reason)}</dd></div></dl></article>)}</div>}
      {report.warnings.length > 0 && <ul className="sustain-warnings">{report.warnings.map(w => <li key={w}>{w}</li>)}</ul>}
    </>}
  </section>
}
