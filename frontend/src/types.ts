export interface Question {
  id: string;
  question_number: number;
  total_questions: number;
  question: string;
  explanation: string;
  question_type: 'choice' | 'text' | 'multi_choice';
  options?: string[];
  default_answer?: string;
}

export interface Project {
  id: string;
  title: string;
  status: 'created' | 'wizard' | 'outline' | 'autopilot' | 'completed';
  created_at: string;
}

export interface OutlineChapter {
  title: string;
  description: string;
  sections: OutlineSection[];
}

export interface OutlineSection {
  title: string;
  content_summary: string;
}

export interface Outline {
  project_id: string;
  title: string;
  paper_type: string;
  paper_type_reason: string;
  chapters: OutlineChapter[];
  expected_figures: Figure[];
  data_sources: string[];
  risk_warnings: RiskWarning[];
}

export interface Figure {
  name: string;
  type: 'chart' | 'table' | 'diagram' | 'flowchart';
  description: string;
}

export interface RiskWarning {
  level: 'high' | 'medium' | 'low';
  message: string;
}

export interface AutopilotStep {
  step_number: number;
  step_name: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  detail?: string;
}

export interface AutopilotStatus {
  project_id: string;
  overall_progress: number;
  current_step: number;
  total_steps: number;
  steps: AutopilotStep[];
  is_completed: boolean;
}

export interface PaperResult {
  project_id: string;
  title: string;
  paper_type: string;
  word_count: number;
  page_count: number;
  quality_score: number;
  risk_indicators: RiskIndicator[];
  submission_advice: string;
  files: DownloadFile[];
  content: string;
}

export interface RiskIndicator {
  name: string;
  level: 'low' | 'medium' | 'high';
  score: number;
  description: string;
}

export interface DownloadFile {
  name: string;
  type: 'word' | 'markdown' | 'references' | 'evidence' | 'quality_report' | 'review_opinion';
  size: string;
  download_url: string;
}

export interface QualityReport {
  overall_score: number;
  dimensions: QualityDimension[];
  suggestions: string[];
}

export interface QualityDimension {
  name: string;
  score: number;
  comment: string;
}

export interface SSEMessage {
  event: string;
  data: string;
}

export interface ResearchFeasibilityReport {
  can_do_empirical: boolean;
  can_do_case_study: boolean;
  can_do_teaching_reform: boolean;
  can_do_grounded_theory: boolean;
  can_do_literature_review: boolean;
  reason: string;
  allowed_paper_types: string[];
  forbidden_claims: string[];
  recommended_path: string;
  data_condition_summary: string;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
}

export interface AutopilotProgressV11 extends AutopilotStatus {
  message?: string;
  why?: string;
  risk_flags?: string[];
  artifact_preview?: any;
}