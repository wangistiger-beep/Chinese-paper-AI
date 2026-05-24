import React from "react";

interface EvidenceItem {
  material_type: string;
  current?: number;
  required?: number;
  reason?: string;
}

interface UploadTarget {
  endpoint: string;
  method: string;
  description: string;
}

interface BlockInfo {
  can_export: boolean;
  block_reasons: string[];
  missing_evidence: EvidenceItem[];
  required_materials: EvidenceItem[];
  action_items: string[];
  upload_targets: UploadTarget[];
  recheck_endpoint: string;
}

interface Props {
  blockInfo: BlockInfo | null;
  loading: boolean;
  onRecheck: () => void;
  onUploadMaterial: () => void;
}

const MATERIAL_LABELS: Record<string, string> = {
  real_literature: "真实参考文献",
  platform_log: "平台日志/数据",
  course_evaluation: "课程评价数据",
  student_feedback: "学生反馈",
  interview_text: "访谈文本",
  course_material: "课程材料",
  case_material: "案例材料",
};

export default function RequiredMaterialsCard({ blockInfo, loading, onRecheck, onUploadMaterial }: Props) {
  if (!blockInfo) {
    return (
      <div className="materials-card">
        <div className="materials-card-header">
          <h3>📋 材料补齐状态</h3>
        </div>
        <p className="muted">加载中...</p>
      </div>
    );
  }

  if (blockInfo.can_export) {
    return (
      <div className="materials-card materials-card-ok">
        <div className="materials-card-header">
          <h3>✅ 证据充足，可以正式导出</h3>
        </div>
        <p>所有必要材料已齐全，数据论断有证据支撑。</p>
      </div>
    );
  }

  const hasMissing = blockInfo.missing_evidence.length > 0;
  const hasRequired = blockInfo.required_materials.length > 0;

  return (
    <div className="materials-card materials-card-warn">
      <div className="materials-card-header">
        <h3>⚠️ 材料不足，无法正式导出</h3>
      </div>

      {blockInfo.block_reasons.length > 0 && (
        <div className="materials-section">
          <h4>阻断原因</h4>
          <ul className="block-reasons">
            {blockInfo.block_reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      {hasMissing && (
        <div className="materials-section">
          <h4>缺少的证据</h4>
          <ul className="missing-list">
            {blockInfo.missing_evidence.map((item, i) => {
              const label = MATERIAL_LABELS[item.material_type] || item.material_type;
              return (
                <li key={i}>
                  <strong>{label}</strong>
                  {item.current !== undefined && item.required !== undefined && (
                    <span className="count-badge">
                      现有 {item.current} / 需要 {item.required}
                    </span>
                  )}
                  {item.reason && <p className="hint">{item.reason}</p>}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {hasRequired && (
        <div className="materials-section">
          <h4>必需材料</h4>
          <ul className="required-list">
            {blockInfo.required_materials.map((item, i) => {
              const label = MATERIAL_LABELS[item.material_type] || item.material_type;
              return (
                <li key={i}>
                  <strong>{label}</strong>
                  {item.reason && <p className="hint">{item.reason}</p>}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {blockInfo.action_items.length > 0 && (
        <div className="materials-section">
          <h4>建议操作</h4>
          <ol className="action-items">
            {blockInfo.action_items.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ol>
        </div>
      )}

      <div className="materials-actions">
        <button className="btn btn-primary" onClick={onUploadMaterial}>
          📤 上传材料
        </button>
        <button className="btn btn-secondary" onClick={onRecheck} disabled={loading}>
          {loading ? "检查中..." : "🔄 重新检查"}
        </button>
      </div>

      <style>{`
        .materials-card {
          background: #fff;
          border-radius: 12px;
          padding: 24px;
          margin: 16px 0;
          box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        }
        .materials-card-ok {
          border-left: 4px solid #22c55e;
        }
        .materials-card-warn {
          border-left: 4px solid #f59e0b;
        }
        .materials-card-header h3 {
          margin: 0 0 8px 0;
          font-size: 16px;
        }
        .materials-section { margin-top: 16px; }
        .materials-section h4 {
          font-size: 14px;
          color: #666;
          margin: 0 0 8px 0;
        }
        .block-reasons li { color: #dc2626; margin: 4px 0; }
        .missing-list li, .required-list li { margin: 8px 0; }
        .count-badge {
          display: inline-block;
          background: #fee2e2;
          color: #dc2626;
          padding: 2px 8px;
          border-radius: 4px;
          font-size: 12px;
          margin-left: 8px;
        }
        .hint { color: #888; font-size: 13px; margin: 4px 0 0 0; }
        .action-items li { margin: 4px 0; }
        .materials-actions {
          display: flex;
          gap: 12px;
          margin-top: 20px;
        }
        .btn {
          padding: 10px 20px;
          border: none;
          border-radius: 8px;
          cursor: pointer;
          font-size: 14px;
          font-weight: 500;
        }
        .btn-primary { background: #2563eb; color: #fff; }
        .btn-secondary { background: #f3f4f6; color: #374151; }
        .btn:disabled { opacity: 0.6; cursor: not-allowed; }
        .muted { color: #999; }
      `}</style>
    </div>
  );
}