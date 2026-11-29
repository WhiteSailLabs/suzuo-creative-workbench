import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { DesignCanvas } from './DesignCanvas'
import type { DesignVersion } from '../types/workbench'

afterEach(cleanup)
const version = { id: 'v3', label: 'V3', parent_version_id: null, brief_revision: 1, source_turn_id: null, artifacts: [{ id: 'artifact_image_yt_final', kind: 'image', url: '/api/workbench/assets/artifact_image_yt_final' }], status: 'selected', created_at: '' } as unknown as DesignVersion

it('degrades gracefully when the demo image or GLB is not delivered yet', () => {
  render(<DesignCanvas versions={[version]} jobs={[]} selectedVersionId="v3" candidateVersionId="v3" onSelectVersion={() => {}} onLockCandidate={() => {}} modelPlaceholder="三维模型制作中" />)
  fireEvent.error(screen.getByRole('img', { name: 'V3 二维概念图' }))
  expect(screen.getByText('二维概念图尚未就绪')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '三维模型' }))
  expect(screen.getByText('三维模型制作中')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: '用候选版本生成 3D' })).not.toBeInTheDocument()
})

it('keeps the original generate-3D prompt when no placeholder is given', () => {
  render(<DesignCanvas versions={[version]} jobs={[]} selectedVersionId="v3" candidateVersionId="v3" onSelectVersion={() => {}} onLockCandidate={() => {}} />)
  fireEvent.click(screen.getByRole('button', { name: '三维模型' }))
  expect(screen.getByRole('button', { name: '用候选版本生成 3D' })).toBeInTheDocument()
})
