import { useEffect, useRef, useState } from 'react'
import { generateIceCrack, type IceCrackParams, type IceCrackResult } from '../lib/api'
import './SustainabilityPanel.css'

export const defaultIceCrackParams: IceCrackParams = { w: 900, h: 1800, frame: 40, cell_top: 110, cell_bottom: 260, bar: 12, tool: 6, seed: 7 }
const sliders: { key: keyof IceCrackParams; label: string; min: number; max: number; step: number }[] = [
  { key: 'w', label: '板宽', min: 300, max: 2400, step: 50 },
  { key: 'h', label: '板高', min: 300, max: 2400, step: 50 },
  { key: 'frame', label: '留边', min: 0, max: 150, step: 5 },
  { key: 'cell_top', label: '顶部碎片尺寸', min: 40, max: 400, step: 5 },
  { key: 'cell_bottom', label: '底部碎片尺寸', min: 40, max: 600, step: 5 },
  { key: 'bar', label: '连接筋宽', min: 2, max: 40, step: 1 },
  { key: 'tool', label: '刀具直径', min: 1, max: 20, step: 0.5 },
]

export function IceCrackPanel({ projectId, debounceMs = 350 }: { projectId: string; debounceMs?: number }) {
  const [params, setParams] = useState<IceCrackParams>(defaultIceCrackParams)
  const [result, setResult] = useState<IceCrackResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const requestId = useRef(0)
  useEffect(() => {
    const id = ++requestId.current
    const timer = setTimeout(() => {
      setBusy(true)
      generateIceCrack(projectId, params)
        .then(data => { if (id === requestId.current) { setResult(data); setError('') } })
        .catch(err => { if (id === requestId.current) setError(err instanceof Error ? err.message : '生成失败') })
        .finally(() => { if (id === requestId.current) setBusy(false) })
    }, debounceMs)
    return () => clearTimeout(timer)
  }, [projectId, params, debounceMs])
  function downloadSvg() {
    if (!result) return
    const url = URL.createObjectURL(new Blob([result.svg], { type: 'image/svg+xml' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `冰裂纹背板_${params.w}x${params.h}_筋${params.bar}_种子${params.seed}.svg`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  const stats = result?.stats
  return <section className="sustain-panel panel-card" aria-label="参数化纹样">
    <header className="sustain-head">
      <div><span className="eyebrow">PARAMETRIC PATTERN</span><h3>参数化纹样 · 冰裂纹背板</h3><p>纹样提取 → 参数化生成 → 切割工艺转译（单位 mm）</p></div>
      <div className="sustain-export"><button type="button" onClick={downloadSvg} disabled={!result}>下载切割 SVG</button></div>
    </header>
    <div className="pattern-layout">
      <div className="pattern-controls">
        {sliders.map(s => <label key={s.key} className="pattern-slider"><span>{s.label}<strong>{params[s.key]}</strong></span><input type="range" aria-label={s.label} min={s.min} max={s.max} step={s.step} value={params[s.key]} onChange={e => setParams(p => ({ ...p, [s.key]: Number(e.target.value) }))} /></label>)}
        <label className="pattern-slider"><span>随机种子<strong>{params.seed}</strong></span><div className="pattern-seed"><input type="number" aria-label="随机种子" min={0} value={params.seed} onChange={e => setParams(p => ({ ...p, seed: Math.max(0, Math.floor(Number(e.target.value) || 0)) }))} /><button type="button" onClick={() => setParams(p => ({ ...p, seed: p.seed + 1 }))}>换一组</button></div></label>
        <button type="button" className="pattern-reset" onClick={() => setParams(defaultIceCrackParams)}>恢复默认</button>
      </div>
      <div className="pattern-preview">
        {result ? <img src={result.preview_png} alt="冰裂纹背板预览" className={busy ? 'is-busy' : ''} /> : <div className="safe-image-placeholder">{error ? '生成失败' : '正在生成…'}</div>}
        {busy && result && <span className="pattern-status" role="status">正在重新生成…</span>}
        {error && <p className="sustain-warnings" role="alert">{error}</p>}
      </div>
      <div className="pattern-stats"><dl aria-label="工艺读数">
        <div><dt>切孔数</dt><dd>{stats?.holes ?? '—'}</dd></div>
        <div><dt>镂空率</dt><dd>{stats ? `${(stats.open_ratio * 100).toFixed(1)}%` : '—'}</dd></div>
        <div><dt>切割总长</dt><dd>{stats ? `${stats.cut_length_m} m` : '—'}</dd></div>
        <div><dt>碎片数</dt><dd>{stats?.cells ?? '—'}</dd></div>
        <div><dt>过小并为实心</dt><dd>{stats?.merged_solid ?? '—'}</dd></div>
      </dl><p>{stats?.note ?? '读数由几何计算得出，非结构计算。'}</p></div>
    </div>
  </section>
}
