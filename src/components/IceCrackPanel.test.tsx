import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import * as api from '../lib/api'
import { IceCrackPanel, defaultIceCrackParams } from './IceCrackPanel'

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.useRealTimers() })
const result = (holes: number): api.IceCrackResult => ({ params: defaultIceCrackParams, svg: '<svg xmlns="http://www.w3.org/2000/svg"></svg>', preview_png: 'data:image/png;base64,AAAA', stats: { panel_mm: [900, 1800], cells: holes, holes, merged_solid: 0, open_ratio: 0.714, cut_length_m: 44.73, note: '几何读数' } })

it('generates with default parameters and shows readings', async () => {
  const spy = vi.spyOn(api, 'generateIceCrack').mockResolvedValue(result(75))
  render(<IceCrackPanel projectId="prj_yitong_display" debounceMs={0} />)
  expect(await screen.findByRole('img', { name: '冰裂纹背板预览' })).toHaveAttribute('src', 'data:image/png;base64,AAAA')
  expect(spy).toHaveBeenCalledWith('prj_yitong_display', defaultIceCrackParams)
  expect(screen.getByText('71.4%')).toBeInTheDocument()
  expect(screen.getByText('44.73 m')).toBeInTheDocument()
  expect(screen.getAllByText('75').length).toBeGreaterThan(0)
})

it('debounces slider changes, sends new parameters and downloads SVG', async () => {
  vi.useFakeTimers()
  const spy = vi.spyOn(api, 'generateIceCrack').mockResolvedValue(result(80))
  render(<IceCrackPanel projectId="prj_yitong_display" debounceMs={300} />)
  fireEvent.change(screen.getByRole('slider', { name: '连接筋宽' }), { target: { value: '20' } })
  fireEvent.change(screen.getByRole('slider', { name: '连接筋宽' }), { target: { value: '22' } })
  await act(async () => { vi.advanceTimersByTime(400) })
  expect(spy).toHaveBeenCalledTimes(1)
  expect(spy).toHaveBeenLastCalledWith('prj_yitong_display', { ...defaultIceCrackParams, bar: 22 })
  fireEvent.click(screen.getByRole('button', { name: '换一组' }))
  await act(async () => { vi.advanceTimersByTime(400) })
  expect(spy).toHaveBeenLastCalledWith('prj_yitong_display', { ...defaultIceCrackParams, bar: 22, seed: 8 })
  const createUrl = vi.fn(() => 'blob:x'); const revoke = vi.fn()
  Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: revoke })
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  fireEvent.click(screen.getByRole('button', { name: '下载切割 SVG' }))
  expect(createUrl).toHaveBeenCalled()
  expect(click).toHaveBeenCalled()
})

it('shows server validation errors', async () => {
  vi.spyOn(api, 'generateIceCrack').mockRejectedValue(new Error('碎片太密'))
  render(<IceCrackPanel projectId="prj_yitong_display" debounceMs={0} />)
  expect(await screen.findByRole('alert')).toHaveTextContent('碎片太密')
})
