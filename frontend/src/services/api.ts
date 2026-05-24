import type {
  Project,
  Question,
  Outline,
  AutopilotStatus,
  PaperResult,
  QualityReport,
} from '../types';

const BASE_URL = '/api';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${url}`, {
    headers: {
      'Content-Type': 'application/json',
    },
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: '请求失败' }));
    throw new Error(error.detail || `HTTP ${response.status}`);
  }

  return response.json();
}

export function createProject(): Promise<Project> {
  return request<Project>('/wizard/start', { method: 'POST' });
}

export function getQuestions(projectId: string): Promise<Question[]> {
  return request<Question[]>(`/wizard/${projectId}/questions`);
}

export function submitAnswer(
  projectId: string,
  questionId: string,
  answer: string
): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/wizard/${projectId}/answer`, {
    method: 'POST',
    body: JSON.stringify({ question_id: questionId, answer }),
  });
}

export function completeWizard(projectId: string): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/wizard/${projectId}/complete`, {
    method: 'POST',
  });
}

export function generateOutline(projectId: string): Promise<Outline> {
  return request<Outline>(`/outline/${projectId}/generate`, { method: 'POST' });
}

export function getOutline(projectId: string): Promise<Outline> {
  return request<Outline>(`/outline/${projectId}`);
}

export function submitFeedback(
  projectId: string,
  feedback: string
): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/outline/${projectId}/feedback`, {
    method: 'POST',
    body: JSON.stringify({ feedback }),
  });
}

export function confirmOutline(projectId: string): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/outline/${projectId}/confirm`, {
    method: 'POST',
  });
}

export function startAutopilot(projectId: string): Promise<{ success: boolean }> {
  return request<{ success: boolean }>(`/autopilot/${projectId}/start`, {
    method: 'POST',
  });
}

export function getAutopilotStatus(projectId: string): Promise<AutopilotStatus> {
  return request<AutopilotStatus>(`/autopilot/${projectId}/status`);
}

export function getResult(projectId: string): Promise<PaperResult> {
  return request<PaperResult>(`/result/${projectId}`);
}

export function getQualityReport(projectId: string): Promise<QualityReport> {
  return request<QualityReport>(`/result/${projectId}/quality-report`);
}

export function getDownloadUrl(projectId: string, fileType: string): string {
  return `${BASE_URL}/result/${projectId}/download/${fileType}`;
}

export async function uploadLiteratureFile(projectId: string, file: File) {
  const formData = new FormData();
  formData.append("file", file);
  const resp = await fetch(`${BASE_URL}/material/${projectId}/literature/file`, {
    method: "POST",
    body: formData,
  });
  return resp.json();
}

export async function uploadDoiList(projectId: string, doiText: string) {
  const formData = new FormData();
  formData.append("doi_text", doiText);
  const resp = await fetch(`${BASE_URL}/material/${projectId}/literature/doi`, {
    method: "POST",
    body: formData,
  });
  return resp.json();
}

export async function uploadReferenceText(projectId: string, text: string) {
  const formData = new FormData();
  formData.append("text", text);
  const resp = await fetch(`${BASE_URL}/material/${projectId}/literature/reference`, {
    method: "POST",
    body: formData,
  });
  return resp.json();
}

export async function searchOpenAlexCandidates(projectId: string, keywords: string, maxResults: number = 20) {
  const formData = new FormData();
  formData.append("keywords", keywords);
  formData.append("max_results", String(maxResults));
  const resp = await fetch(`${BASE_URL}/material/${projectId}/literature/openalex/search`, {
    method: "POST",
    body: formData,
  });
  return resp.json();
}

export async function confirmOpenAlexCandidate(projectId: string, candidate: Record<string, unknown>) {
  const resp = await fetch(`${BASE_URL}/material/${projectId}/literature/openalex/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(candidate),
  });
  return resp.json();
}

export async function uploadDataFile(projectId: string, file: File, dataType: string = "platform_log") {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("data_type", dataType);
  const resp = await fetch(`${BASE_URL}/material/${projectId}/data/file`, {
    method: "POST",
    body: formData,
  });
  return resp.json();
}

export async function uploadTextMaterial(projectId: string, file: File, materialType: string) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("material_type", materialType);
  const resp = await fetch(`${BASE_URL}/material/${projectId}/text`, {
    method: "POST",
    body: formData,
  });
  return resp.json();
}

export async function listMaterials(projectId: string) {
  const resp = await fetch(`${BASE_URL}/material/${projectId}/list`);
  return resp.json();
}

export async function recheckEvidence(projectId: string) {
  const resp = await fetch(`${BASE_URL}/material/${projectId}/recheck`, { method: "POST" });
  return resp.json();
}