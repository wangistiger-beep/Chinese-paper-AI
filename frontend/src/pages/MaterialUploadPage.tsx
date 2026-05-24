import React, { useState, useCallback } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  uploadLiteratureFile,
  uploadDoiList,
  uploadReferenceText,
  uploadDataFile,
  uploadTextMaterial,
  listMaterials,
} from "../services/api";

type TabId = "literature" | "doi" | "reference" | "data" | "text" | "materials";

interface UploadFeedback {
  success: boolean;
  message: string;
  evidenceIds: string[];
}

export default function MaterialUploadPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<TabId>("literature");
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState<UploadFeedback | null>(null);
  const [materialsList, setMaterialsList] = useState<Array<Record<string, unknown>>>([]);

  const [doiText, setDoiText] = useState("");
  const [refText, setRefText] = useState("");
  const [textMaterialType, setTextMaterialType] = useState("course_material");

  const pid = projectId || "";

  const handleUploadLiterature = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    try {
      const result = await uploadLiteratureFile(pid, file);
      setFeedback({
        success: result.success,
        message: `解析完成: ${result.parsed_count} 条参考文献`,
        evidenceIds: result.evidence_ids || [],
      });
    } catch (err) {
      setFeedback({ success: false, message: `上传失败: ${String(err)}`, evidenceIds: [] });
    }
    setLoading(false);
  }, [pid]);

  const handleUploadDoi = useCallback(async () => {
    if (!doiText.trim()) return;
    setLoading(true);
    try {
      const result = await uploadDoiList(pid, doiText);
      setFeedback({
        success: result.success,
        message: `解析完成: ${result.parsed_count} 个 DOI`,
        evidenceIds: result.evidence_ids || [],
      });
      setDoiText("");
    } catch (err) {
      setFeedback({ success: false, message: `上传失败: ${String(err)}`, evidenceIds: [] });
    }
    setLoading(false);
  }, [pid, doiText]);

  const handleUploadReference = useCallback(async () => {
    if (!refText.trim()) return;
    setLoading(true);
    try {
      const result = await uploadReferenceText(pid, refText);
      setFeedback({
        success: result.success,
        message: `解析完成: ${result.parsed_count} 条参考文献`,
        evidenceIds: result.evidence_ids || [],
      });
      setRefText("");
    } catch (err) {
      setFeedback({ success: false, message: `上传失败: ${String(err)}`, evidenceIds: [] });
    }
    setLoading(false);
  }, [pid, refText]);

  const handleUploadData = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    try {
      const result = await uploadDataFile(pid, file, "platform_log");
      setFeedback({
        success: result.success,
        message: `解析完成: ${result.parsed_count} 个数据文件`,
        evidenceIds: result.evidence_ids || [],
      });
    } catch (err) {
      setFeedback({ success: false, message: `上传失败: ${String(err)}`, evidenceIds: [] });
    }
    setLoading(false);
  }, [pid]);

  const handleUploadText = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    try {
      const result = await uploadTextMaterial(pid, file, textMaterialType);
      setFeedback({
        success: result.success,
        message: `解析完成: ${result.parsed_count} 个材料`,
        evidenceIds: result.evidence_ids || [],
      });
    } catch (err) {
      setFeedback({ success: false, message: `上传失败: ${String(err)}`, evidenceIds: [] });
    }
    setLoading(false);
  }, [pid, textMaterialType]);

  const handleLoadMaterials = useCallback(async () => {
    try {
      const data = await listMaterials(pid);
      setMaterialsList(data.materials || []);
    } catch {
      // ignore
    }
  }, [pid]);

  const tabs: { id: TabId; label: string; icon: string }[] = [
    { id: "literature", label: "文献题录文件", icon: "📄" },
    { id: "doi", label: "DOI 列表", icon: "🔗" },
    { id: "reference", label: "粘贴参考文献", icon: "📋" },
    { id: "data", label: "数据文件", icon: "📊" },
    { id: "text", label: "文本材料", icon: "📝" },
    { id: "materials", label: "已上传材料", icon: "📦" },
  ];

  return (
    <div className="material-upload-page">
      <div className="page-header">
        <button className="back-btn" onClick={() => navigate(-1)}>← 返回</button>
        <h2>📤 上传材料</h2>
        <p className="subtitle">上传真实文献、数据、课程材料，让论文有据可依</p>
      </div>

      <div className="tabs">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            className={`tab ${activeTab === tab.id ? "active" : ""}`}
            onClick={() => { setActiveTab(tab.id); setFeedback(null); if (tab.id === "materials") handleLoadMaterials(); }}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>

      <div className="tab-content">
        {activeTab === "literature" && (
          <div className="upload-section">
            <h3>上传文献题录文件</h3>
            <p className="hint">支持 CSV/TXT 格式，每行一条参考文献（GB/T 7714 格式）</p>
            <input type="file" accept=".csv,.txt" onChange={handleUploadLiterature} disabled={loading} />
            {loading && <p className="loading">解析中...</p>}
          </div>
        )}

        {activeTab === "doi" && (
          <div className="upload-section">
            <h3>上传 DOI 列表</h3>
            <p className="hint">每行一个 DOI，或逗号分隔。系统将自动通过 Crossref 验证</p>
            <textarea
              value={doiText}
              onChange={(e) => setDoiText(e.target.value)}
              placeholder="10.1000/xyz123&#10;10.1000/abc456&#10;10.1000/def789"
              rows={6}
              disabled={loading}
            />
            <button className="btn btn-primary" onClick={handleUploadDoi} disabled={loading || !doiText.trim()}>
              {loading ? "验证中..." : "验证 DOI 并保存"}
            </button>
          </div>
        )}

        {activeTab === "reference" && (
          <div className="upload-section">
            <h3>粘贴参考文献</h3>
            <p className="hint">粘贴 GB/T 7714 格式参考文献文本，系统自动解析</p>
            <textarea
              value={refText}
              onChange={(e) => setRefText(e.target.value)}
              placeholder="张三, 李四. 数字化转型对企业绩效的影响[J]. 管理世界, 2024, 40(3): 100-115.&#10;王五. 人工智能赋能高等教育[M]. 北京: 高等教育出版社, 2023."
              rows={8}
              disabled={loading}
            />
            <button className="btn btn-primary" onClick={handleUploadReference} disabled={loading || !refText.trim()}>
              {loading ? "解析中..." : "解析并保存"}
            </button>
          </div>
        )}

        {activeTab === "data" && (
          <div className="upload-section">
            <h3>上传数据文件</h3>
            <p className="hint">支持 CSV/Excel 格式。平台日志、课程评价等结构化数据</p>
            <input type="file" accept=".csv,.xlsx,.xls" onChange={handleUploadData} disabled={loading} />
            {loading && <p className="loading">解析中...</p>}
          </div>
        )}

        {activeTab === "text" && (
          <div className="upload-section">
            <h3>上传文本材料</h3>
            <select
              value={textMaterialType}
              onChange={(e) => setTextMaterialType(e.target.value)}
              disabled={loading}
            >
              <option value="course_material">课程材料</option>
              <option value="case_material">案例材料</option>
              <option value="interview_text">访谈文本</option>
              <option value="student_feedback">学生反馈</option>
            </select>
            <p className="hint">支持 TXT/Markdown 格式</p>
            <input type="file" accept=".txt,.md" onChange={handleUploadText} disabled={loading} />
            {loading && <p className="loading">解析中...</p>}
          </div>
        )}

        {activeTab === "materials" && (
          <div className="upload-section">
            <h3>已上传材料清单</h3>
            {materialsList.length === 0 ? (
              <p className="muted">暂无上传材料</p>
            ) : (
              <ul className="materials-list">
                {materialsList.map((m, i) => (
                  <li key={i}>
                    <span className="filename">{String(m.filename || "")}</span>
                    <span className="size">{String(m.size_bytes || 0)} bytes</span>
                    <span className="date">{String(m.uploaded_at || "")}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {feedback && (
          <div className={`feedback ${feedback.success ? "success" : "error"}`}>
            <p>{feedback.message}</p>
            {feedback.evidenceIds.length > 0 && (
              <p className="evidence-ids">
                写入 EvidenceStore: {feedback.evidenceIds.join(", ")}
              </p>
            )}
          </div>
        )}
      </div>

      <style>{`
        .material-upload-page {
          max-width: 800px;
          margin: 0 auto;
          padding: 24px 16px;
        }
        .page-header { margin-bottom: 24px; }
        .page-header h2 { margin: 8px 0 4px; font-size: 22px; }
        .subtitle { color: #888; font-size: 14px; margin: 0; }
        .back-btn {
          background: none;
          border: none;
          color: #2563eb;
          cursor: pointer;
          font-size: 14px;
          padding: 0;
        }
        .tabs {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 24px;
          border-bottom: 2px solid #e5e7eb;
          padding-bottom: 12px;
        }
        .tab {
          padding: 8px 16px;
          border: none;
          background: #f3f4f6;
          border-radius: 8px;
          cursor: pointer;
          font-size: 14px;
          transition: all 0.2s;
        }
        .tab.active {
          background: #2563eb;
          color: #fff;
        }
        .tab-content {
          background: #fff;
          border-radius: 12px;
          padding: 24px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        }
        .upload-section h3 { margin: 0 0 8px; font-size: 16px; }
        .hint { color: #888; font-size: 13px; margin: 0 0 16px; }
        textarea {
          width: 100%;
          padding: 12px;
          border: 2px solid #e5e7eb;
          border-radius: 8px;
          font-size: 14px;
          font-family: monospace;
          resize: vertical;
        }
        input[type="file"] { margin: 12px 0; }
        select {
          width: 100%;
          padding: 10px;
          border: 2px solid #e5e7eb;
          border-radius: 8px;
          font-size: 14px;
          margin-bottom: 12px;
        }
        .btn {
          padding: 10px 20px;
          border: none;
          border-radius: 8px;
          cursor: pointer;
          font-size: 14px;
          font-weight: 500;
          margin-top: 12px;
        }
        .btn-primary { background: #2563eb; color: #fff; }
        .btn:disabled { opacity: 0.6; cursor: not-allowed; }
        .loading { color: #2563eb; font-size: 14px; margin-top: 8px; }
        .feedback {
          margin-top: 20px;
          padding: 12px 16px;
          border-radius: 8px;
        }
        .feedback.success { background: #dcfce7; color: #166534; }
        .feedback.error { background: #fee2e2; color: #dc2626; }
        .evidence-ids { font-size: 12px; color: #888; margin-top: 4px; }
        .muted { color: #999; }
        .materials-list li {
          display: flex;
          gap: 16px;
          padding: 8px 0;
          border-bottom: 1px solid #f3f4f6;
          font-size: 13px;
        }
        .filename { flex: 1; font-weight: 500; }
        .size { color: #888; }
        .date { color: #aaa; font-size: 12px; }
      `}</style>
    </div>
  );
}