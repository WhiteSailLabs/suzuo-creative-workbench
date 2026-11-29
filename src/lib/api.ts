import type { AssetFilters, AssetManifest, AssetPatch, AssetRecord, AssetRelations, ConversationTurn, CulturalReference, DesignDirection, DesignVersion, DirectionCreate, GenerationJob, ProjectCreate, ProjectSummary, Proposal, ProposalAudience, ReviewCreate, ReviewRecord, ReviewStatus, StageGateAction, StageGateContext, StageGateResult, Workspace } from '../types/workbench'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''
// Used by App only to load the legacy project on first launch.
export const DEFAULT_PROJECT_ID = 'prj_suzhou_incense'

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : (detail as { reason?: string })?.reason ?? `请求失败（${status}）`)
    this.status = status
    this.detail = detail
  }
}
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers: { 'Content-Type': 'application/json', ...init?.headers } })
  if (!response.ok) {
    let detail: unknown
    try { detail = (await response.json()).detail } catch { /* Non-JSON error response. */ }
    throw new ApiError(response.status, detail)
  }
  return response.json() as Promise<T>
}
const projectPath = (projectId: string) => `/api/workbench/projects/${encodeURIComponent(projectId)}`
const post = (payload?: unknown): RequestInit => ({ method: 'POST', ...(payload === undefined ? {} : { body: JSON.stringify(payload) }) })
export function listProjects() { return request<ProjectSummary[]>('/api/workbench/projects') }
export function createProject(payload: ProjectCreate) { return request<Workspace>('/api/workbench/projects', post(payload)) }
export function getWorkspace(projectId: string) { return request<Workspace>(projectPath(projectId)) }
export function patchCulturalReference(projectId: string, referenceId: string, patch: Partial<Pick<CulturalReference, 'kind' | 'title' | 'statement' | 'source_title' | 'source_url' | 'note' | 'verified'>>) { return request<CulturalReference>(`${projectPath(projectId)}/culture/${encodeURIComponent(referenceId)}`, { method: 'PATCH', body: JSON.stringify(patch) }) }
export function createDirection(projectId: string, payload: DirectionCreate) { return request<DesignDirection>(`${projectPath(projectId)}/directions`, post(payload)) }
export function activateDirection(projectId: string, directionId: string) { return request<Workspace>(`${projectPath(projectId)}/directions/${encodeURIComponent(directionId)}/activate`, { method: 'PATCH' }) }
export function createTurn(text: string, projectId: string, correctedTurnId?: string) { return request<ConversationTurn>(`${projectPath(projectId)}/turns`, post({ text, corrected_turn_id: correctedTurnId })) }
export function assetUrl(artifactId: string) { return `${API_BASE_URL}/api/workbench/assets/${encodeURIComponent(artifactId)}` }
export function createImageJob(sourceTurnId: string | undefined, baseVersionId: string | undefined, projectId: string, context?: Pick<StageGateContext, 'changes' | 'preserve'>, resourceIds: string[] = []) { return request<GenerationJob>(`${projectPath(projectId)}/image-jobs`, post({ source_turn_id: sourceTurnId, base_version_id: baseVersionId, resource_ids: resourceIds, ...context })) }
export function createRodinJob(versionId: string, projectId: string, inputMode: 'image' | 'text' = 'image') { return request<GenerationJob>(`${projectPath(projectId)}/rodin-jobs`, post({ version_id: versionId, input_mode: inputMode })) }
export function getJob(jobId: string, projectId: string) { return request<GenerationJob>(`${projectPath(projectId)}/jobs/${encodeURIComponent(jobId)}`) }
export function retryJob(jobId: string, projectId: string) { return request<GenerationJob>(`${projectPath(projectId)}/jobs/${encodeURIComponent(jobId)}/retry`, post()) }
export function selectCandidate(versionId: string, projectId: string) { return request<DesignVersion>(`${projectPath(projectId)}/versions/${encodeURIComponent(versionId)}/candidate`, post()) }
export function getProposal(projectId: string, audience?: ProposalAudience) { return request<Proposal>(`${projectPath(projectId)}/proposal${audience ? `?audience=${audience}` : ''}`) }
export function listAssets(projectId: string, filters: AssetFilters = {}) { return request<AssetRecord[]>(`${projectPath(projectId)}/assets?${new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== undefined) as [string, string][])}`) }
export function patchAsset(projectId: string, assetId: string, patch: AssetPatch) { return request<AssetRecord>(`${projectPath(projectId)}/assets/${encodeURIComponent(assetId)}`, { method: 'PATCH', body: JSON.stringify(patch) }) }
export function getAssetRelations(projectId: string, assetId: string) { return request<AssetRelations>(`${projectPath(projectId)}/assets/${encodeURIComponent(assetId)}/relations`) }
export function addProposalAsset(projectId: string, assetId: string) { return request<{ proposal_asset_ids: string[] }>(`${projectPath(projectId)}/proposal-assets/${encodeURIComponent(assetId)}`, post()) }
export function removeProposalAsset(projectId: string, assetId: string) { return request<{ proposal_asset_ids: string[] }>(`${projectPath(projectId)}/proposal-assets/${encodeURIComponent(assetId)}`, { method: 'DELETE' }) }
export function createReview(projectId: string, payload: ReviewCreate) { return request<ReviewRecord>(`${projectPath(projectId)}/reviews`, post(payload)) }
export function resolveReview(projectId: string, reviewId: string, status: Exclude<ReviewStatus, 'pending'>, comment?: string) { return request<ReviewRecord>(`${projectPath(projectId)}/reviews/${encodeURIComponent(reviewId)}`, { method: 'PATCH', body: JSON.stringify({ status, comment }) }) }
export function checkStageGate(projectId: string, action: StageGateAction, context: StageGateContext = {}) { return request<StageGateResult>(`${projectPath(projectId)}/stage-gates/${action}`, post(context)) }
export function getManifest(projectId: string, audience: ProposalAudience = 'internal') { return request<AssetManifest>(`${projectPath(projectId)}/manifest?audience=${audience}`) }
export function manifestUrl(projectId: string, audience: ProposalAudience = 'internal') { return `${API_BASE_URL}${projectPath(projectId)}/manifest?audience=${audience}` }
// Asset URLs can be provider URLs or API-relative paths; keep the recorded file URL.
export function assetDownloadUrl(url: string) {
  if (url.startsWith('/')) return `${API_BASE_URL}${url}`
  return /^(https?:|data:|blob:)/i.test(url) ? url : ''
}

export type DesignResource = { id: string; title: string; description: string; image_url: string; source_url: string; source: string; license: string; agent_reason?: string; design_translation?: string }
export function searchResources(projectId: string, query: string) { return request<{ resources: DesignResource[]; warning: string }>(`${projectPath(projectId)}/resources?q=${encodeURIComponent(query)}`) }

export type SustainabilityVerdict = 'feasible' | 'conditional' | 'not_recommended' | 'unknown'
export type SustainableMaterial = { id: string; name: string; category?: string; recyclability?: string; eco_note?: string; process: string[]; limits?: string; cost_level?: string; sources: { title?: string; url?: string }[]; missing?: boolean }
export type SustainabilityCandidate = { material_id: string; material_name: string; verdict: SustainabilityVerdict; verdict_label: string; reason: string; material: SustainableMaterial }
export type SustainabilityComponent = { id: string; name: string; function: string; load: string; baseline: { material?: string; issue?: string }; candidates: SustainabilityCandidate[]; recommend: string | null }
export type SustainabilityBomRow = { component_id: string; component: string; material_id: string; material: string; category: string; recyclability: string; cost_level: string; verdict: SustainabilityVerdict; verdict_label: string; replaces: string; quantity: string; eco_note: string }
export type SustainabilityConstruction = { component_id: string; component: string; function: string; load: string; material: string; fabrication: string[]; connections: string[]; assembly: string; limits: string; reason: string }
export type SustainabilityReport = { project_id: string; updated: string; demo: boolean; note: string; components: SustainabilityComponent[]; bom: SustainabilityBomRow[]; construction: SustainabilityConstruction[]; materials: SustainableMaterial[]; warnings: string[] }
export function getSustainability(projectId: string) { return request<SustainabilityReport>(`${projectPath(projectId)}/sustainability`) }
export function sustainabilityExportUrl(projectId: string, format: 'md' | 'json') { return `${API_BASE_URL}${projectPath(projectId)}/sustainability/export?format=${format}` }
export function demoFileUrl(projectId: string, fileName: string) { return `${API_BASE_URL}${projectPath(projectId)}/files/${encodeURIComponent(fileName)}` }
// Projects that ship with a sustainable-material dataset.
export const sustainabilityProjectIds = ['prj_yitong_display']

export type IceCrackParams = { w: number; h: number; frame: number; cell_top: number; cell_bottom: number; bar: number; tool: number; seed: number }
export type IceCrackResult = { params: IceCrackParams; svg: string; preview_png: string; stats: { panel_mm: [number, number]; cells: number; holes: number; merged_solid: number; open_ratio: number; cut_length_m: number; note: string } }
export function generateIceCrack(projectId: string, params: IceCrackParams) { return request<IceCrackResult>(`${projectPath(projectId)}/patterns/ice-crack`, post(params)) }
