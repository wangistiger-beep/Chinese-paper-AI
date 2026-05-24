import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { startAutopilot, getAutopilotStatus } from '../services/api';
import type { AutopilotStep, AutopilotStatus, AutopilotProgressV11 } from '../types';

const COLORS = {
  primary: '#1a56db',
  bg: '#f8fafc',
  cardBg: '#ffffff',
  text: '#1e293b',
  textSecondary: '#64748b',
  textMuted: '#94a3b8',
  border: '#e2e8f0',
  success: '#10b981',
  successBg: '#ecfdf5',
  warning: '#f59e0b',
  warningBg: '#fffbeb',
  danger: '#ef4444',
  dangerBg: '#fef2f2',
};

const PAGE_STYLE: React.CSSProperties = {
  minHeight: '100vh',
  backgroundColor: COLORS.bg,
  display: 'flex',
  flexDirection: 'column',
};

const HEADER_STYLE: React.CSSProperties = {
  backgroundColor: '#ffffff',
  borderBottom: `1px solid ${COLORS.border}`,
  padding: '16px 40px',
  display: 'flex',
  alignItems: 'center',
  gap: '12px',
};

const DEFAULT_STEPS: AutopilotStep[] = [
  { step_number: 1, step_name: '初始化写作引擎', status: 'pending' },
  { step_number: 2, step_name: '检索中文文献', status: 'pending' },
  { step_number: 3, step_name: '检索英文文献', status: 'pending' },
  { step_number: 4, step_name: '筛选高质量文献', status: 'pending' },
  { step_number: 5, step_name: '提取文献关键信息', status: 'pending' },
  { step_number: 6, step_name: '构建理论框架', status: 'pending' },
  { step_number: 7, step_name: '撰写引言与背景', status: 'pending' },
  { step_number: 8, step_name: '撰写文献综述', status: 'pending' },
  { step_number: 9, step_name: '撰写研究方法', status: 'pending' },
  { step_number: 10, step_name: '数据收集与分析', status: 'pending' },
  { step_number: 11, step_name: '撰写结果分析', status: 'pending' },
  { step_number: 12, step_name: '撰写讨论部分', status: 'pending' },
  { step_number: 13, step_name: '撰写结论与展望', status: 'pending' },
  { step_number: 14, step_name: '生成图表', status: 'pending' },
  { step_number: 15, step_name: '参考文献整理', status: 'pending' },
  { step_number: 16, step_name: '格式排版', status: 'pending' },
  { step_number: 17, step_name: '摘要与关键词', status: 'pending' },
  { step_number: 18, step_name: '文献证据表', status: 'pending' },
  { step_number: 19, step_name: '质量自查', status: 'pending' },
  { step_number: 20, step_name: '模拟审稿', status: 'pending' },
  { step_number: 21, step_name: '最终检查与润色', status: 'pending' },
  { step_number: 22, step_name: '生成下载文件', status: 'pending' },
];

const STEP_EXPLANATIONS: Record<string, string> = {
  '初始化写作引擎': '系统正在加载写作模型和配置，准备开始论文生成',
  '检索中文文献': '在中文数据库中搜索与您主题相关的高质量学术文献',
  '检索英文文献': '在英文数据库中搜索与您主题相关的高质量学术文献',
  '筛选高质量文献': '基于引用次数、期刊等级和相关性筛选最有价值的文献',
  '提取文献关键信息': '从文献中提取核心观点、数据和结论，为您的论文提供支持',
  '构建理论框架': '基于文献综述，构建适合您研究的理论框架',
  '撰写引言与背景': '介绍研究背景、问题提出和研究意义',
  '撰写文献综述': '系统梳理相关研究，指出已有研究的不足和您的创新点',
  '撰写研究方法': '详细说明您的研究设计、数据收集和分析方法',
  '数据收集与分析': '如果有数据，将进行分析和可视化呈现',
  '撰写结果分析': '呈现研究发现并进行深入分析',
  '撰写讨论部分': '讨论研究结果的意义、局限性和未来研究方向',
  '撰写结论与展望': '总结全文，指出研究贡献和未来工作方向',
  '生成图表': '根据论文内容创建数据可视化图表',
  '参考文献整理': '格式化参考文献列表，符合期刊要求',
  '格式排版': '按照标准格式对论文进行整体排版',
  '摘要与关键词': '撰写中英文摘要和关键词',
  '文献证据表': '生成详细的文献引用证据表，支持论文中的每一个论断',
  '质量自查': '进行论文质量检查，包括逻辑、结构和表达',
  '模拟审稿': '从审稿人角度对论文进行评估并提供修改建议',
  '最终检查与润色': '进行最终的语言润色和格式检查',
  '生成下载文件': '打包所有文件供您下载',
};

export function AutopilotPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();

  const [status, setStatus] = useState<AutopilotProgressV11 | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [currentMessage, setCurrentMessage] = useState('系统正在初始化...');
  const [currentWhy, setCurrentWhy] = useState('准备开始自动写作');
  const [riskFlags, setRiskFlags] = useState<string[]>([]);
  const [artifactPreview, setArtifactPreview] = useState<any>(null);
  
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const navigatedRef = useRef(false);

  const pollStatus = useCallback(async () => {
    if (!projectId) return;
    try {
      const data = await getAutopilotStatus(projectId);
      setStatus(data);
      
      if (data.message) {
        setCurrentMessage(data.message);
      }
      if (data.why) {
        setCurrentWhy(data.why);
      }
      if (data.risk_flags) {
        setRiskFlags(data.risk_flags);
      }
      if (data.artifact_preview) {
        setArtifactPreview(data.artifact_preview);
      }

      if (data.is_completed && !navigatedRef.current) {
        navigatedRef.current = true;
        if (pollingRef.current) {
          clearInterval(pollingRef.current);
          pollingRef.current = null;
        }
        setTimeout(() => {
          navigate(`/result/${projectId}`);
        }, 2000);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '获取进度失败');
    }
  }, [projectId, navigate]);

  useEffect(() => {
    if (!projectId) return;
    navigatedRef.current = false;

    const init = async () => {
      setLoading(true);
      setError('');
      try {
        await startAutopilot(projectId);
        await pollStatus();
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : '启动写作失败');
      } finally {
        setLoading(false);
      }

      pollingRef.current = setInterval(() => {
        pollStatus();
      }, 3000);
    };

    init();

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
        pollingRef.current = null;
      }
    };
  }, [projectId, pollStatus]);

  const steps = status?.steps ?? DEFAULT_STEPS;
  const progress = status?.overall_progress ?? 0;
  const completedCount = steps.filter((s) => s.status === 'completed').length;
  const totalSteps = steps.length;
  const currentStep = steps.find(s => s.status === 'running');

  useEffect(() => {
    if (currentStep) {
      setCurrentMessage(currentStep.step_name);
      setCurrentWhy(STEP_EXPLANATIONS[currentStep.step_name] || '正在处理中...');
    }
  }, [currentStep]);

  if (loading) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>🤖 自动写作</span>
        </div>
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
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
            <p style={{ color: COLORS.textSecondary, fontSize: '16px' }}>正在启动写作引擎...</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={PAGE_STYLE}>
      <div style={HEADER_STYLE}>
        <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>🤖 自动写作</span>
        <span style={{ fontSize: '13px', color: COLORS.textMuted }}>论文正在自动生成中，请耐心等待</span>
      </div>

      <div style={{ flex: 1, overflowY: 'auto' }}>
        <div style={{ maxWidth: '880px', margin: '0 auto', padding: '40px 24px' }}>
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

          <div style={{ textAlign: 'center', marginBottom: '32px' }}>
            <h1 style={{
              fontSize: '28px',
              fontWeight: 800,
              color: COLORS.text,
              marginBottom: '8px',
            }}>
              系统正在自动生成论文...
            </h1>
          </div>

          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '16px',
            padding: '32px',
            marginBottom: '24px',
          }}>
            <div style={{ marginBottom: '24px' }}>
              <h2 style={{
                fontSize: '22px',
                fontWeight: 700,
                color: COLORS.primary,
                marginBottom: '12px',
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
              }}>
                <span style={{ fontSize: '28px', animation: 'pulse 1.5s ease-in-out infinite' }}>⏳</span>
                {currentMessage}
              </h2>
              <p style={{
                fontSize: '14px',
                color: COLORS.textSecondary,
                lineHeight: 1.7,
                margin: 0,
              }}>
                💡 {currentWhy}
              </p>
            </div>

            {artifactPreview && (
              <div style={{
                backgroundColor: '#f8fafc',
                border: `1px dashed ${COLORS.border}`,
                borderRadius: '10px',
                padding: '16px',
                marginBottom: '20px',
              }}>
                <h4 style={{ fontSize: '14px', fontWeight: 600, color: COLORS.text, marginBottom: '8px' }}>
                  📄 产出物预览
                </h4>
                <div style={{ fontSize: '13px', color: COLORS.textMuted }}>
                  {typeof artifactPreview === 'string' ? artifactPreview : JSON.stringify(artifactPreview)}
                </div>
              </div>
            )}

            {riskFlags.length > 0 && (
              <div style={{
                backgroundColor: COLORS.warningBg,
                border: `1px solid ${COLORS.warning}`,
                borderRadius: '10px',
                padding: '16px',
                marginBottom: '20px',
              }}>
                <h4 style={{ fontSize: '14px', fontWeight: 600, color: '#92400e', marginBottom: '10px' }}>
                  ⚠️ 风险提示
                </h4>
                <ul style={{ margin: 0, paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  {riskFlags.map((risk, idx) => (
                    <li key={idx} style={{ fontSize: '13px', color: '#92400e' }}>
                      {risk}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'baseline',
              marginBottom: '12px',
            }}>
              <span style={{ fontSize: '14px', fontWeight: 600, color: COLORS.text }}>总体进度</span>
              <span style={{
                fontSize: '32px',
                fontWeight: 800,
                color: COLORS.primary,
              }}>
                {Math.round(progress)}%
              </span>
            </div>
            <div style={{
              width: '100%',
              height: '12px',
              backgroundColor: '#e2e8f0',
              borderRadius: '6px',
              overflow: 'hidden',
              marginBottom: '10px',
            }}>
              <div style={{
                height: '100%',
                width: `${progress}%`,
                backgroundColor: COLORS.primary,
                borderRadius: '6px',
                transition: 'width 0.6s ease',
                background: `linear-gradient(90deg, ${COLORS.primary}, ${COLORS.success})`,
              }} />
            </div>
            <div style={{
              fontSize: '13px',
              color: COLORS.textMuted,
            }}>
              已完成 {completedCount} / {totalSteps} 步
            </div>
          </div>

          <div style={{
            backgroundColor: COLORS.cardBg,
            border: `1px solid ${COLORS.border}`,
            borderRadius: '12px',
            padding: '24px',
            marginBottom: '24px',
          }}>
            <h3 style={{ fontSize: '16px', fontWeight: 700, color: COLORS.text, marginBottom: '16px' }}>
              📋 详细进度
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {steps.map((step, idx) => {
                const isCompleted = step.status === 'completed';
                const isRunning = step.status === 'running';
                const isFailed = step.status === 'failed';

                let statusIcon = '⬜';
                let statusColor = COLORS.textMuted;
                let bgColor = 'transparent';
                let borderColor = COLORS.border;

                if (isCompleted) {
                  statusIcon = '✅';
                  statusColor = COLORS.success;
                  bgColor = COLORS.successBg;
                  borderColor = '#86efac';
                } else if (isRunning) {
                  statusIcon = '⏳';
                  statusColor = COLORS.primary;
                  bgColor = '#eff6ff';
                  borderColor = '#bfdbfe';
                } else if (isFailed) {
                  statusIcon = '❌';
                  statusColor = COLORS.danger;
                  bgColor = COLORS.dangerBg;
                  borderColor = '#fecaca';
                }

                return (
                  <div key={idx} style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '12px',
                    padding: '14px 18px',
                    backgroundColor: bgColor,
                    border: `1px solid ${borderColor}`,
                    borderRadius: '10px',
                    transition: 'all 0.3s ease',
                  }}>
                    <span style={{
                      fontSize: '18px',
                      flexShrink: 0,
                      animation: isRunning ? 'pulse 1.5s ease-in-out infinite' : 'none',
                    }}>
                      {statusIcon}
                    </span>
                    <span style={{
                      width: '28px',
                      height: '28px',
                      borderRadius: '50%',
                      backgroundColor: isCompleted ? COLORS.success : isRunning ? COLORS.primary : '#e2e8f0',
                      color: '#fff',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '12px',
                      fontWeight: 700,
                      flexShrink: 0,
                    }}>
                      {step.step_number}
                    </span>
                    <span style={{
                      fontSize: '15px',
                      fontWeight: isRunning ? 600 : 400,
                      color: statusColor,
                      flex: 1,
                    }}>
                      {step.step_name}
                    </span>
                    {step.detail && (
                      <span style={{
                        fontSize: '12px',
                        color: COLORS.textMuted,
                        maxWidth: '200px',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}>
                        {step.detail}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          <div style={{
            backgroundColor: '#f0f9ff',
            border: '1px solid #bae6fd',
            borderRadius: '12px',
            padding: '20px 24px',
          }}>
            <h4 style={{ fontSize: '14px', fontWeight: 600, color: '#0369a1', marginBottom: '8px' }}>
              💡 下一步
            </h4>
            <p style={{ fontSize: '13px', color: '#075985', margin: 0 }}>
              论文生成完成后，您将能够下载完整的 Word 文档、Markdown 格式文件、参考文献列表、质量检查报告等。
            </p>
          </div>

          <style>{`
            @keyframes pulse {
              0%, 100% { opacity: 1; }
              50% { opacity: 0.5; }
            }
          `}</style>
        </div>
      </div>
    </div>
  );
}
