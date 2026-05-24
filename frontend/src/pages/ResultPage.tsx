import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getResult, getQualityReport, getDownloadUrl, recheckEvidence } from '../services/api';
import type { PaperResult, QualityReport } from '../types';
import RequiredMaterialsCard from '../components/RequiredMaterialsCard';

const COLORS = {
  primary: '#1a56db',
  bg: '#f8fafc',
  cardBg: '#ffffff',
  text: '#1e293b',
  textSecondary: '#64748b',
  textMuted: '#94a3b8',
  border: '#e2e8f0',
  success: '#10b981',
  warning: '#f59e0b',
  danger: '#ef4444',
};

const PAGE_STYLE: React.CSSProperties = {
  minHeight: '100vh',
  backgroundColor: COLORS.bg,
};

const HEADER_STYLE: React.CSSProperties = {
  backgroundColor: '#ffffff',
  borderBottom: `1px solid ${COLORS.border}`,
  padding: '16px 40px',
  display: 'flex',
  alignItems: 'center',
  gap: '12px',
};

const fileIcons: Record<string, string> = {
  word: '📄',
  markdown: '📝',
  references: '📚',
  evidence: '📋',
  quality_report: '📊',
  review_opinion: '🔍',
};

const fileLabels: Record<string, string> = {
  word: '论文全文 Word',
  markdown: 'Markdown 版本',
  references: '参考文献列表',
  evidence: '文献证据表',
  quality_report: '质量检查报告',
  review_opinion: '模拟审稿意见',
};

export function ResultPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();

  const [result, setResult] = useState<PaperResult | null>(null);
  const [qualityReport, setQualityReport] = useState<QualityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [downloading, setDownloading] = useState<string | null>(null);
  const [qualityReportLoading, setQualityReportLoading] = useState(true);
  const [blockInfo, setBlockInfo] = useState<Record<string, unknown> | null>(null);
  const [recheckLoading, setRecheckLoading] = useState(false);

  useEffect(() => {
    if (!projectId) return;
    loadData();
    loadBlockInfo();
  }, [projectId]);

  const loadBlockInfo = async () => {
    try {
      const info = await recheckEvidence(projectId!);
      setBlockInfo(info);
    } catch {
      // recheck may fail in test mode, ignore
    }
  };

  const handleRecheck = async () => {
    setRecheckLoading(true);
    try {
      const info = await recheckEvidence(projectId!);
      setBlockInfo(info);
    } catch {
      // ignore
    }
    setRecheckLoading(false);
  };

  const handleUploadMaterial = () => {
    navigate(`/material/${projectId}`);
  };

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [paper, report] = await Promise.all([
        getResult(projectId!),
        getQualityReport(projectId!).catch(() => null),
      ]);
      setResult(paper);
      setQualityReport(report);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '加载结果失败');
    } finally {
      setLoading(false);
      setQualityReportLoading(false);
    }
  };

  const handleDownload = async (fileType: string, fileName: string) => {
    if (!projectId) return;
    setDownloading(fileType);
    try {
      const url = getDownloadUrl(projectId, fileType);
      const a = document.createElement('a');
      a.href = url;
      a.download = fileName;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } catch {
      window.open(getDownloadUrl(projectId, fileType), '_blank');
    } finally {
      setDownloading(null);
    }
  };

  if (loading) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>🎉 论文成品</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
          <div style={{ textAlign: 'center' }}>
            <div style={{
              width: '48px',
              height: '48px',
              border: `4px solid ${COLORS.border}`,
              borderTopColor: COLORS.primary,
              borderRadius: '50%',
              animation: 'spin 0.8s linear infinite',
              margin: '0 auto 16px',
            }} />
            <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
            <p style={{ color: COLORS.textSecondary, fontSize: '16px' }}>正在加载论文结果...</p>
          </div>
        </div>
      </div>
    );
  }

  if (error || !result) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>🎉 论文成品</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
          <div style={{
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            borderRadius: '12px',
            padding: '32px',
            textAlign: 'center',
            maxWidth: '480px',
          }}>
            <div style={{ fontSize: '48px', marginBottom: '12px' }}>⚠️</div>
            <p style={{ color: '#dc2626', fontSize: '16px', marginBottom: '16px' }}>{error || '未找到论文数据'}</p>
            <button
              onClick={loadData}
              style={{
                backgroundColor: COLORS.primary,
                color: '#fff',
                border: 'none',
                borderRadius: '8px',
                padding: '10px 24px',
                fontSize: '14px',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              重试
            </button>
          </div>
        </div>
      </div>
    );
  }

  const scoreColor = result.quality_score >= 80 ? COLORS.success : result.quality_score >= 60 ? COLORS.warning : COLORS.danger;
  const riskLevelColors: Record<string, { bg: string; text: string }> = {
    low: { bg: '#ecfdf5', text: '#065f46' },
    medium: { bg: '#fffbeb', text: '#92400e' },
    high: { bg: '#fef2f2', text: '#991b1b' },
  };

  const circumference = 2 * Math.PI * 54;
  const strokeDashoffset = circumference - (result.quality_score / 100) * circumference;

  return (
    <div style={PAGE_STYLE}>
      <div style={HEADER_STYLE}>
        <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>🎉 论文成品</span>
        <span style={{ fontSize: '13px', color: COLORS.textMuted }}>论文已生成完成，请查看并下载</span>
      </div>

      <div style={{ maxWidth: '920px', margin: '0 auto', padding: '40px 24px 80px' }}>
        <div style={{ textAlign: 'center', marginBottom: '40px' }}>
          <div style={{ fontSize: '56px', marginBottom: '12px' }}>🎉</div>
          <h1 style={{
            fontSize: '30px',
            fontWeight: 800,
            color: COLORS.text,
            marginBottom: '8px',
          }}>
            论文已生成完成
          </h1>
        </div>

        <RequiredMaterialsCard
          blockInfo={blockInfo as Record<string, unknown>}
          loading={recheckLoading}
          onRecheck={handleRecheck}
          onUploadMaterial={handleUploadMaterial}
        />

        <div style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '24px',
          marginBottom: '28px',
        }}>
          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '14px',
            padding: '28px',
          }}>
            <h3 style={{
              fontSize: '16px',
              fontWeight: 700,
              color: COLORS.text,
              marginBottom: '18px',
              paddingBottom: '12px',
              borderBottom: `1px solid ${COLORS.border}`,
            }}>
              📋 论文基本信息
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '14px' }}>
                <span style={{ color: COLORS.textSecondary }}>标题</span>
                <span style={{ color: COLORS.text, fontWeight: 600, textAlign: 'right', maxWidth: '60%' }}>
                  {result.title}
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '14px' }}>
                <span style={{ color: COLORS.textSecondary }}>类型</span>
                <span style={{
                  backgroundColor: COLORS.primary,
                  color: '#fff',
                  padding: '4px 14px',
                  borderRadius: '14px',
                  fontSize: '12px',
                  fontWeight: 600,
                }}>
                  {result.paper_type}
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '14px' }}>
                <span style={{ color: COLORS.textSecondary }}>字数</span>
                <span style={{ color: COLORS.text, fontWeight: 600 }}>
                  {result.word_count?.toLocaleString() || '-'} 字
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '14px' }}>
                <span style={{ color: COLORS.textSecondary }}>页数</span>
                <span style={{ color: COLORS.text, fontWeight: 600 }}>{result.page_count || '-'} 页</span>
              </div>
            </div>
          </div>

          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '14px',
            padding: '28px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
          }}>
            <h3 style={{
              fontSize: '16px',
              fontWeight: 700,
              color: COLORS.text,
              marginBottom: '20px',
              width: '100%',
              paddingBottom: '12px',
              borderBottom: `1px solid ${COLORS.border}`,
            }}>
              📊 综合质量评分
            </h3>
            <div style={{ position: 'relative', width: '160px', height: '160px' }}>
              <svg width="160" height="160" viewBox="0 0 160 160">
                <circle
                  cx="80"
                  cy="80"
                  r="54"
                  fill="none"
                  stroke="#e2e8f0"
                  strokeWidth="12"
                />
                <circle
                  cx="80"
                  cy="80"
                  r="54"
                  fill="none"
                  stroke={scoreColor}
                  strokeWidth="12"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={strokeDashoffset}
                  transform="rotate(-90 80 80)"
                  style={{ transition: 'stroke-dashoffset 1s ease' }}
                />
              </svg>
              <div style={{
                position: 'absolute',
                top: '50%',
                left: '50%',
                transform: 'translate(-50%, -50%)',
                textAlign: 'center',
              }}>
                <div style={{ fontSize: '40px', fontWeight: 800, color: scoreColor }}>
                  {result.quality_score}
                </div>
                <div style={{ fontSize: '13px', color: COLORS.textMuted, marginTop: '4px' }}>分</div>
              </div>
            </div>
            <p style={{
              fontSize: '13px',
              color: COLORS.textMuted,
              marginTop: '16px',
              textAlign: 'center',
            }}>
              {result.quality_score >= 80 
                ? '优秀！论文质量很高' 
                : result.quality_score >= 60 
                  ? '良好，建议根据质量报告优化' 
                  : '需要根据建议进行较多修改'}
            </p>
          </div>
        </div>

        {result.risk_indicators && result.risk_indicators.length > 0 && (
          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '14px',
            padding: '24px 28px',
            marginBottom: '28px',
          }}>
            <h3 style={{
              fontSize: '16px',
              fontWeight: 700,
              color: COLORS.text,
              marginBottom: '18px',
            }}>
              ⚠️ 风险指标
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '16px' }}>
              {result.risk_indicators.map((indicator, idx) => {
                const colors = riskLevelColors[indicator.level] || riskLevelColors.medium;
                return (
                  <div key={idx} style={{
                    backgroundColor: colors.bg,
                    borderRadius: '12px',
                    padding: '18px',
                    textAlign: 'center',
                  }}>
                    <div style={{
                      fontSize: '14px',
                      fontWeight: 600,
                      color: colors.text,
                      marginBottom: '8px',
                    }}>
                      {indicator.name}
                    </div>
                    <div style={{
                      fontSize: '28px',
                      fontWeight: 800,
                      color: colors.text,
                      marginBottom: '6px',
                    }}>
                      {indicator.score}
                    </div>
                    <div style={{ fontSize: '12px', color: colors.text, opacity: 0.85 }}>
                      {indicator.description}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {result.submission_advice && (
          <div style={{
            backgroundColor: '#f0f9ff',
            border: '1px solid #bae6fd',
            borderRadius: '12px',
            padding: '22px 26px',
            marginBottom: '28px',
          }}>
            <h3 style={{
              fontSize: '16px',
              fontWeight: 700,
              color: '#0369a1',
              marginBottom: '12px',
            }}>
              💡 投稿建议
            </h3>
            <p style={{ fontSize: '14px', color: '#075985', lineHeight: 1.8, margin: 0 }}>
              {result.submission_advice}
            </p>
          </div>
        )}

        {qualityReport && (
          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '14px',
            padding: '26px 28px',
            marginBottom: '32px',
          }}>
            <h3 style={{
              fontSize: '16px',
              fontWeight: 700,
              color: COLORS.text,
              marginBottom: '22px',
            }}>
              📈 质量评估详情
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '18px', marginBottom: '24px' }}>
              {qualityReport.dimensions && qualityReport.dimensions.map((dim, idx) => (
                <div key={idx}>
                  <div style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    marginBottom: '8px',
                  }}>
                    <span style={{ fontSize: '14px', fontWeight: 500, color: COLORS.text }}>
                      {dim.name}
                    </span>
                    <span style={{ fontSize: '14px', fontWeight: 700, color: COLORS.primary }}>
                      {dim.score}/100
                    </span>
                  </div>
                  <div style={{
                    width: '100%',
                    height: '8px',
                    backgroundColor: '#e2e8f0',
                    borderRadius: '4px',
                    overflow: 'hidden',
                  }}>
                    <div style={{
                      height: '100%',
                      width: `${dim.score}%`,
                      backgroundColor: COLORS.primary,
                      borderRadius: '4px',
                      transition: 'width 0.5s ease',
                    }} />
                  </div>
                  {dim.comment && (
                    <p style={{
                      fontSize: '12px',
                      color: COLORS.textMuted,
                      margin: '6px 0 0',
                      lineHeight: 1.6,
                    }}>
                      {dim.comment}
                    </p>
                  )}
                </div>
              ))}
            </div>

            {qualityReport.suggestions && qualityReport.suggestions.length > 0 && (
              <div style={{
                backgroundColor: '#f8fafc',
                borderRadius: '10px',
                padding: '18px 20px',
              }}>
                <h4 style={{
                  fontSize: '14px',
                  fontWeight: 700,
                  color: COLORS.text,
                  marginBottom: '12px',
                }}>
                  💬 改进建议
                </h4>
                <ul style={{
                  margin: 0,
                  paddingLeft: '20px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px',
                }}>
                  {qualityReport.suggestions.map((s, idx) => (
                    <li key={idx} style={{
                      fontSize: '13px',
                      color: COLORS.textSecondary,
                      lineHeight: 1.7,
                    }}>
                      {s}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        <div style={{
          backgroundColor: COLORS.cardBg,
          border: `1px solid ${COLORS.border}`,
          borderRadius: '14px',
          padding: '26px 28px',
          marginBottom: '36px',
        }}>
          <h3 style={{
            fontSize: '16px',
            fontWeight: 700,
            color: COLORS.text,
            marginBottom: '20px',
          }}>
            📥 下载文件
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {result.files.map((file, idx) => (
              <div key={idx} style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '16px 18px',
                backgroundColor: '#f8fafc',
                borderRadius: '10px',
                border: `1px solid ${COLORS.border}`,
                transition: 'all 0.15s ease',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
                  <span style={{ fontSize: '28px' }}>{fileIcons[file.type] || '📎'}</span>
                  <div>
                    <div style={{ fontSize: '14px', fontWeight: 600, color: COLORS.text }}>
                      {fileLabels[file.type] || file.name}
                    </div>
                    <div style={{ fontSize: '12px', color: COLORS.textMuted }}>
                      {file.size}
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => handleDownload(file.type, file.name)}
                  disabled={downloading === file.type}
                  style={{
                    padding: '10px 24px',
                    fontSize: '13px',
                    fontWeight: 600,
                    color: '#fff',
                    backgroundColor: downloading === file.type ? '#93c5fd' : COLORS.primary,
                    border: 'none',
                    borderRadius: '8px',
                    cursor: downloading === file.type ? 'not-allowed' : 'pointer',
                    transition: 'all 0.15s ease',
                    fontFamily: 'inherit',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {downloading === file.type ? '下载中...' : '下载'}
                </button>
              </div>
            ))}
          </div>
        </div>

        <div style={{ textAlign: 'center' }}>
          <button
            onClick={() => navigate('/')}
            style={{
              padding: '14px 56px',
              fontSize: '16px',
              fontWeight: 600,
              color: '#fff',
              backgroundColor: COLORS.primary,
              border: 'none',
              borderRadius: '12px',
              cursor: 'pointer',
              transition: 'all 0.15s ease',
              boxShadow: '0 4px 14px rgba(26, 86, 219, 0.3)',
              fontFamily: 'inherit',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.backgroundColor = '#1e40af';
              e.currentTarget.style.transform = 'translateY(-1px)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.backgroundColor = COLORS.primary;
              e.currentTarget.style.transform = 'translateY(0)';
            }}
          >
            🆕 开始新论文
          </button>
        </div>
      </div>
    </div>
  );
}
