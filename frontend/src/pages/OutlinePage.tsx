import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getOutline, generateOutline, submitFeedback, confirmOutline } from '../services/api';
import type { Outline, ResearchFeasibilityReport } from '../types';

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
  riskHigh: '#fef3c7',
  riskMedium: '#fff7ed',
  riskLow: '#f0fdf4',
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

const mockFeasibilityReport: ResearchFeasibilityReport = {
  can_do_empirical: true,
  can_do_case_study: true,
  can_do_teaching_reform: true,
  can_do_grounded_theory: false,
  can_do_literature_review: true,
  reason: '根据您提供的信息，您有一定的教学实践经验，适合进行案例研究或教学改革类型的论文。实证研究需要更多数据支持，建议先从案例研究入手。',
  allowed_paper_types: ['案例研究', '教学改革', '文献综述'],
  forbidden_claims: ['重大理论创新', '填补国内外空白'],
  recommended_path: '建议采用案例研究方法，选择1-2个典型案例进行深入分析，这样既可以保证研究深度，又不需要大规模数据收集。',
  data_condition_summary: '您提到可以获得相关教学资料，这为案例研究提供了基础。建议补充一些学生反馈或教学效果数据。',
  risk_level: 'medium',
};

export function OutlinePage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();

  const [outline, setOutline] = useState<Outline | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [submittingFeedback, setSubmittingFeedback] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState('');
  const [feasibilityReport, setFeasibilityReport] = useState<ResearchFeasibilityReport>(mockFeasibilityReport);

  useEffect(() => {
    if (!projectId) return;
    loadOutline();
  }, [projectId]);

  const loadOutline = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getOutline(projectId!);
      setOutline(data);
    } catch {
      generateOutlineData();
    } finally {
      setLoading(false);
    }
  };

  const generateOutlineData = async () => {
    setGenerating(true);
    setError('');
    try {
      const data = await generateOutline(projectId!);
      setOutline(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '生成大纲失败');
    } finally {
      setGenerating(false);
    }
  };

  const handleSubmitFeedback = async () => {
    if (!projectId || !feedback.trim()) return;
    setSubmittingFeedback(true);
    setError('');
    try {
      await submitFeedback(projectId, feedback);
      setFeedback('');
      generateOutlineData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '提交反馈失败');
    } finally {
      setSubmittingFeedback(false);
    }
  };

  const handleConfirm = async () => {
    if (!projectId) return;
    setConfirming(true);
    setError('');
    try {
      await confirmOutline(projectId);
      navigate(`/autopilot/${projectId}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '确认大纲失败');
    } finally {
      setConfirming(false);
    }
  };

  if (loading || generating) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📋 论文大纲</span>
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
            <p style={{ color: COLORS.textSecondary, fontSize: '16px' }}>
              {generating ? '正在生成论文大纲...' : '正在加载大纲...'}
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (error && !outline) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📋 论文大纲</span>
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
            <p style={{ color: '#dc2626', fontSize: '16px', marginBottom: '16px' }}>{error}</p>
            <button
              onClick={generateOutlineData}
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
              重新生成
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!outline) return null;

  const riskLevelColors: Record<string, { bg: string; border: string; text: string }> = {
    high: { bg: COLORS.riskHigh, border: '#fcd34d', text: '#92400e' },
    medium: { bg: COLORS.riskMedium, border: '#fdba74', text: '#9a3412' },
    low: { bg: COLORS.riskLow, border: '#86efac', text: '#166534' },
  };

  const figureTypeIcons: Record<string, string> = {
    chart: '📊',
    table: '📋',
    diagram: '🔷',
    flowchart: '🔀',
  };

  const getRiskBadgeColor = (level: string) => {
    switch (level) {
      case 'low': return { bg: '#dcfce7', text: '#166534' };
      case 'medium': return { bg: '#fef3c7', text: '#92400e' };
      case 'high': return { bg: '#fee2e2', text: '#991b1b' };
      case 'critical': return { bg: '#fecaca', text: '#7f1d1d' };
      default: return { bg: '#f1f5f9', text: '#475569' };
    }
  };

  return (
    <div style={PAGE_STYLE}>
      <div style={HEADER_STYLE}>
        <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📋 论文大纲</span>
        <span style={{ fontSize: '13px', color: COLORS.textMuted }}>请确认大纲后开始自动写作</span>
      </div>

      <div style={{ maxWidth: '880px', margin: '0 auto', padding: '40px 24px 80px' }}>
        {error && (
          <div style={{
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            borderRadius: '8px',
            padding: '10px 16px',
            color: '#dc2626',
            fontSize: '13px',
            marginBottom: '20px',
          }}>
            {error}
          </div>
        )}

        <h1 style={{
          fontSize: '36px',
          fontWeight: 800,
          color: COLORS.text,
          marginBottom: '20px',
          lineHeight: 1.4,
        }}>
          {outline.title}
        </h1>

        <div style={{ display: 'flex', gap: '12px', marginBottom: '32px', flexWrap: 'wrap', alignItems: 'center' }}>
          <span style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            backgroundColor: COLORS.primary,
            color: '#fff',
            padding: '8px 18px',
            borderRadius: '20px',
            fontSize: '14px',
            fontWeight: 600,
          }}>
            📝 {outline.paper_type}
          </span>
          <div style={{
            backgroundColor: '#f0f9ff',
            border: '1px solid #bae6fd',
            borderRadius: '10px',
            padding: '12px 18px',
            fontSize: '14px',
            color: '#0369a1',
            lineHeight: 1.6,
            flex: 1,
            minWidth: '250px',
          }}>
            <strong>推荐理由：</strong>{outline.paper_type_reason}
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '32px' }}>
          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '12px',
            padding: '24px',
          }}>
            <h3 style={{ fontSize: '16px', fontWeight: 700, color: COLORS.text, marginBottom: '16px' }}>
              ❓ 研究问题
            </h3>
            <ul style={{ margin: 0, paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <li style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
                如何提高在线教学的学生参与度？
              </li>
              <li style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
                混合式教学模式对学习效果有何影响？
              </li>
              <li style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
                教师在在线教学中面临哪些挑战？
              </li>
            </ul>
          </div>

          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '12px',
            padding: '24px',
          }}>
            <h3 style={{ fontSize: '16px', fontWeight: 700, color: COLORS.text, marginBottom: '16px' }}>
              👥 研究对象
            </h3>
            <ul style={{ margin: 0, paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <li style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
                某高校 2 个班级的本科生
              </li>
              <li style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
                相关课程的授课教师
              </li>
            </ul>
          </div>
        </div>

        <div style={{
          backgroundColor: COLORS.cardBg,
          border: `1px solid ${COLORS.border}`,
          borderRadius: '12px',
          padding: '24px',
          marginBottom: '32px',
        }}>
          <h3 style={{ fontSize: '16px', fontWeight: 700, color: COLORS.text, marginBottom: '16px' }}>
            📚 资料/数据来源
          </h3>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {outline.data_sources.length > 0 ? (
              outline.data_sources.map((source, idx) => (
                <span key={idx} style={{
                  backgroundColor: '#f8fafc',
                  color: COLORS.textSecondary,
                  padding: '8px 16px',
                  borderRadius: '8px',
                  fontSize: '13px',
                  border: `1px solid ${COLORS.border}`,
                }}>
                  {source}
                </span>
              ))
            ) : (
              <span style={{ color: COLORS.textMuted, fontSize: '14px' }}>课程资料、学生作业、访谈记录、教学日志</span>
            )}
          </div>
        </div>

        <div style={{ marginBottom: '32px' }}>
          <h2 style={{
            fontSize: '20px',
            fontWeight: 700,
            color: COLORS.text,
            marginBottom: '20px',
            paddingBottom: '8px',
            borderBottom: `2px solid ${COLORS.primary}`,
          }}>
            📖 章节大纲
          </h2>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            {outline.chapters.map((chapter, idx) => (
              <div key={idx} style={{
                backgroundColor: COLORS.cardBg,
                border: `1px solid ${COLORS.border}`,
                borderRadius: '12px',
                padding: '24px',
                transition: 'box-shadow 0.2s',
              }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '14px', marginBottom: '12px' }}>
                  <span style={{
                    backgroundColor: COLORS.primary,
                    color: '#fff',
                    width: '36px',
                    height: '36px',
                    borderRadius: '10px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '15px',
                    fontWeight: 700,
                    flexShrink: 0,
                  }}>
                    {idx + 1}
                  </span>
                  <div style={{ flex: 1 }}>
                    <h3 style={{ fontSize: '18px', fontWeight: 700, color: COLORS.text, margin: '0 0 8px 0' }}>
                      {chapter.title}
                    </h3>
                    <p style={{
                      fontSize: '13px',
                      color: COLORS.textMuted,
                      lineHeight: 1.7,
                      margin: 0,
                    }}>
                      {chapter.description}
                    </p>
                  </div>
                </div>
                {chapter.sections.length > 0 && (
                  <div style={{ marginLeft: '50px', display: 'flex', flexDirection: 'column', gap: '10px', marginTop: '12px' }}>
                    {chapter.sections.map((section, sIdx) => (
                      <div key={sIdx} style={{
                        fontSize: '14px',
                        color: COLORS.textSecondary,
                        paddingLeft: '16px',
                        borderLeft: `2px solid ${COLORS.border}`,
                      }}>
                        <span style={{ fontWeight: 600, color: COLORS.text }}>{section.title}</span>
                        <span style={{ margin: '0 6px', color: COLORS.textMuted }}>—</span>
                        <span style={{ color: COLORS.textMuted }}>{section.content_summary}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {outline.expected_figures.length > 0 && (
          <div style={{ marginBottom: '32px' }}>
            <h2 style={{
              fontSize: '20px',
              fontWeight: 700,
              color: COLORS.text,
              marginBottom: '16px',
            }}>
              📊 预计图表
            </h2>
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))',
              gap: '12px',
            }}>
              {outline.expected_figures.map((fig, idx) => (
                <div key={idx} style={{
                  backgroundColor: COLORS.cardBg,
                  border: `1px solid ${COLORS.border}`,
                  borderRadius: '10px',
                  padding: '16px',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '12px',
                }}>
                  <span style={{ fontSize: '28px' }}>{figureTypeIcons[fig.type] || '📌'}</span>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: '14px', fontWeight: 600, color: COLORS.text, marginBottom: '4px' }}>
                      {fig.name}
                    </div>
                    <div style={{ fontSize: '12px', color: COLORS.textMuted, lineHeight: 1.5 }}>
                      {fig.description}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div style={{ marginBottom: '32px' }}>
          <h2 style={{
            fontSize: '20px',
            fontWeight: 700,
            color: COLORS.text,
            marginBottom: '16px',
          }}>
            📋 研究可行性报告
          </h2>
          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '12px',
            padding: '24px',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '20px' }}>
              <span style={{ fontSize: '14px', fontWeight: 600, color: COLORS.textSecondary }}>风险等级：</span>
              <span style={{
                ...getRiskBadgeColor(feasibilityReport.risk_level),
                padding: '4px 12px',
                borderRadius: '12px',
                fontSize: '13px',
                fontWeight: 600,
                textTransform: 'uppercase',
              }}>
                {feasibilityReport.risk_level}
              </span>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '20px' }}>
              <div style={{
                backgroundColor: feasibilityReport.can_do_empirical ? '#f0fdf4' : '#fef2f2',
                padding: '12px',
                borderRadius: '8px',
                border: `1px solid ${feasibilityReport.can_do_empirical ? '#86efac' : '#fecaca'}`,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}>
                <span>{feasibilityReport.can_do_empirical ? '✅' : '❌'}</span>
                <span style={{ fontSize: '14px', color: COLORS.text }}>实证研究</span>
              </div>
              <div style={{
                backgroundColor: feasibilityReport.can_do_case_study ? '#f0fdf4' : '#fef2f2',
                padding: '12px',
                borderRadius: '8px',
                border: `1px solid ${feasibilityReport.can_do_case_study ? '#86efac' : '#fecaca'}`,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}>
                <span>{feasibilityReport.can_do_case_study ? '✅' : '❌'}</span>
                <span style={{ fontSize: '14px', color: COLORS.text }}>案例研究</span>
              </div>
              <div style={{
                backgroundColor: feasibilityReport.can_do_literature_review ? '#f0fdf4' : '#fef2f2',
                padding: '12px',
                borderRadius: '8px',
                border: `1px solid ${feasibilityReport.can_do_literature_review ? '#86efac' : '#fecaca'}`,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}>
                <span>{feasibilityReport.can_do_literature_review ? '✅' : '❌'}</span>
                <span style={{ fontSize: '14px', color: COLORS.text }}>文献综述</span>
              </div>
              <div style={{
                backgroundColor: feasibilityReport.can_do_teaching_reform ? '#f0fdf4' : '#fef2f2',
                padding: '12px',
                borderRadius: '8px',
                border: `1px solid ${feasibilityReport.can_do_teaching_reform ? '#86efac' : '#fecaca'}`,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}>
                <span>{feasibilityReport.can_do_teaching_reform ? '✅' : '❌'}</span>
                <span style={{ fontSize: '14px', color: COLORS.text }}>教学改革</span>
              </div>
            </div>

            <div style={{ marginBottom: '16px' }}>
              <h4 style={{ fontSize: '14px', fontWeight: 600, color: COLORS.text, marginBottom: '8px' }}>
                推荐路径
              </h4>
              <p style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6, margin: 0 }}>
                {feasibilityReport.recommended_path}
              </p>
            </div>

            <div style={{ marginBottom: '16px' }}>
              <h4 style={{ fontSize: '14px', fontWeight: 600, color: COLORS.text, marginBottom: '8px' }}>
                数据条件评估
              </h4>
              <p style={{ fontSize: '14px', color: COLORS.textSecondary, lineHeight: 1.6, margin: 0 }}>
                {feasibilityReport.data_condition_summary}
              </p>
            </div>

            {feasibilityReport.forbidden_claims.length > 0 && (
              <div>
                <h4 style={{ fontSize: '14px', fontWeight: 600, color: COLORS.warning, marginBottom: '8px' }}>
                  ⚠️ 避免使用的表述
                </h4>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                  {feasibilityReport.forbidden_claims.map((claim, idx) => (
                    <span key={idx} style={{
                      backgroundColor: '#fef3c7',
                      color: '#92400e',
                      padding: '6px 12px',
                      borderRadius: '6px',
                      fontSize: '12px',
                      border: '1px solid #fcd34d',
                    }}>
                      {claim}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {outline.risk_warnings.length > 0 && (
          <div style={{ marginBottom: '32px' }}>
            <h2 style={{
              fontSize: '20px',
              fontWeight: 700,
              color: COLORS.text,
              marginBottom: '16px',
            }}>
              ⚠️ 风险提示
            </h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {outline.risk_warnings.map((risk, idx) => {
                const colors = riskLevelColors[risk.level] || riskLevelColors.medium;
                return (
                  <div key={idx} style={{
                    backgroundColor: colors.bg,
                    border: `1px solid ${colors.border}`,
                    borderRadius: '10px',
                    padding: '14px 18px',
                    fontSize: '14px',
                    color: colors.text,
                    lineHeight: 1.6,
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '10px',
                  }}>
                    <span style={{ fontSize: '18px', flexShrink: 0 }}>
                      {risk.level === 'high' ? '🔴' : risk.level === 'medium' ? '🟡' : '🟢'}
                    </span>
                    <span>{risk.message}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        <div style={{
          backgroundColor: COLORS.cardBg,
          border: `1px solid ${COLORS.border}`,
          borderRadius: '12px',
          padding: '24px',
          marginBottom: '32px',
        }}>
          <h3 style={{
            fontSize: '17px',
            fontWeight: 700,
            color: COLORS.text,
            marginBottom: '12px',
          }}>
            ✏️ 修改意见
          </h3>
          <p style={{
            fontSize: '14px',
            color: COLORS.textMuted,
            marginBottom: '16px',
            lineHeight: 1.6,
          }}>
            如果对大纲不满意，可以在此输入修改意见，系统会根据您的反馈重新生成大纲。
            例如：&quot;第二章需要增加数据来源说明&quot;、&quot;请改用实验研究方法&quot; 等。
          </p>
          <textarea
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder="输入您的修改意见..."
            style={{
              width: '100%',
              minHeight: '100px',
              padding: '14px',
              fontSize: '15px',
              color: COLORS.text,
              border: `2px solid ${COLORS.border}`,
              borderRadius: '10px',
              outline: 'none',
              resize: 'vertical',
              fontFamily: 'inherit',
              lineHeight: 1.6,
              transition: 'border-color 0.2s',
              backgroundColor: '#fff',
            }}
            onFocus={(e) => { e.currentTarget.style.borderColor = COLORS.primary; }}
            onBlur={(e) => { e.currentTarget.style.borderColor = COLORS.border; }}
          />
          <div style={{ marginTop: '18px', display: 'flex', gap: '12px' }}>
            <button
              onClick={handleSubmitFeedback}
              disabled={submittingFeedback || !feedback.trim()}
              style={{
                padding: '12px 28px',
                fontSize: '15px',
                fontWeight: 600,
                color: submittingFeedback || !feedback.trim() ? COLORS.textMuted : COLORS.primary,
                backgroundColor: 'transparent',
                border: `1px solid ${submittingFeedback || !feedback.trim() ? COLORS.border : COLORS.primary}`,
                borderRadius: '10px',
                cursor: submittingFeedback || !feedback.trim() ? 'not-allowed' : 'pointer',
                transition: 'all 0.15s ease',
                fontFamily: 'inherit',
              }}
            >
              {submittingFeedback ? '提交中...' : '🔄 重新生成大纲'}
            </button>
            <button
              onClick={handleConfirm}
              disabled={confirming}
              style={{
                padding: '12px 32px',
                fontSize: '15px',
                fontWeight: 600,
                color: '#fff',
                backgroundColor: confirming ? '#93c5fd' : COLORS.primary,
                border: 'none',
                borderRadius: '10px',
                cursor: confirming ? 'not-allowed' : 'pointer',
                transition: 'all 0.15s ease',
                boxShadow: confirming ? 'none' : '0 2px 8px rgba(26,86,219,0.25)',
                fontFamily: 'inherit',
              }}
            >
              {confirming ? '处理中...' : '确认大纲，开始自动写作 🚀'}
            </button>
          </div>
        </div>

        <div style={{
          backgroundColor: '#f0f9ff',
          border: '1px solid #bae6fd',
          borderRadius: '12px',
          padding: '24px',
        }}>
          <h3 style={{
            fontSize: '17px',
            fontWeight: 700,
            color: '#0369a1',
            marginBottom: '16px',
          }}>
            🎯 确认大纲后，系统将自动完成以下工作：
          </h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {[
              '检索并筛选相关学术文献',
              '提取关键数据与理论依据',
              '按照大纲结构逐章撰写',
              '自动生成图表与数据可视化',
              '进行格式排版与参考文献整理',
              '生成质量检查报告与投稿建议',
            ].map((item, idx) => (
              <div key={idx} style={{
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
                fontSize: '14px',
                color: '#075985',
              }}>
                <span style={{
                  width: '24px',
                  height: '24px',
                  borderRadius: '50%',
                  backgroundColor: '#bae6fd',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '12px',
                  fontWeight: 700,
                  color: '#0369a1',
                  flexShrink: 0,
                }}>
                  {idx + 1}
                </span>
                {item}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
