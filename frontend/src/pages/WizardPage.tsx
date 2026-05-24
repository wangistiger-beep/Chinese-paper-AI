import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getQuestions, submitAnswer, completeWizard } from '../services/api';
import type { Question } from '../types';

const COLORS = {
  primary: '#1a56db',
  primaryLight: '#dbeafe',
  bg: '#f8fafc',
  cardBg: '#ffffff',
  text: '#1e293b',
  textSecondary: '#64748b',
  textMuted: '#94a3b8',
  border: '#e2e8f0',
  success: '#10b981',
  warning: '#f59e0b',
  optionHover: '#eff6ff',
  optionSelected: '#dbeafe',
  optionBorder: '#bfdbfe',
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
  boxShadow: '0 1px 3px rgba(0,0,0,0.04)',
};

const PROGRESS_BAR_CONTAINER: React.CSSProperties = {
  width: '100%',
  height: '6px',
  backgroundColor: '#e2e8f0',
  borderRadius: '3px',
  overflow: 'hidden',
};

export function WizardPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();

  const [questions, setQuestions] = useState<Question[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [selectedOption, setSelectedOption] = useState<string | null>(null);
  const [textInput, setTextInput] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [error, setError] = useState('');
  const [animating, setAnimating] = useState(false);
  const [showSystemFeedback, setShowSystemFeedback] = useState<{
    visible: boolean;
    text: string;
    type: 'info' | 'warning' | 'loading';
  }>({ visible: false, text: '', type: 'info' });

  useEffect(() => {
    if (!projectId) return;
    loadQuestions();
  }, [projectId]);

  const loadQuestions = async () => {
    setLoading(true);
    setError('');
    try {
      const qs = await getQuestions(projectId!);
      setQuestions(qs);
      const saved: Record<string, string> = {};
      qs.forEach((q) => {
        if (q.default_answer) saved[q.id] = q.default_answer;
      });
      setAnswers(saved);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '加载问题失败');
    } finally {
      setLoading(false);
    }
  };

  const currentQuestion = questions[currentIndex];
  const progress = questions.length > 0 ? ((currentIndex + 1) / questions.length) * 100 : 0;
  const isAnswered = currentQuestion ? !!answers[currentQuestion.id] : false;

  const simulateSystemFeedback = useCallback((selectedAnswer: string) => {
    setShowSystemFeedback({
      visible: true,
      text: '系统正在分析您的回答...',
      type: 'loading',
    });

    setTimeout(() => {
      let feedbackText = '您的回答已记录，系统将继续下一步。';
      let feedbackType: 'info' | 'warning' = 'info';

      if (selectedAnswer === '__unsure__') {
        feedbackText = '👤 系统判断：您可能没有明确的偏好，我们建议您选择\"教学改革\"或\"案例研究\"类型的论文，这类论文相对容易完成。';
        feedbackType = 'info';
      } else if (selectedAnswer.includes('不确定')) {
        feedbackText = '👤 系统判断：考虑到您的情况，我们建议采用文献综述的方法，这样不需要原始数据收集。';
        feedbackType = 'warning';
      } else {
        feedbackText = '✓ 系统已理解您的选择，这个方向很适合您的情况。';
      }

      setShowSystemFeedback({
        visible: true,
        text: feedbackText,
        type: feedbackType,
      });
    }, 1500);
  }, []);

  const handleSelectOption = useCallback((option: string) => {
    if (!currentQuestion) return;
    setSelectedOption(option);
    setAnswers((prev) => ({ ...prev, [currentQuestion.id]: option }));
    simulateSystemFeedback(option);
  }, [currentQuestion, simulateSystemFeedback]);

  const handleTextChange = useCallback((value: string) => {
    setTextInput(value);
    if (currentQuestion) {
      setAnswers((prev) => ({ ...prev, [currentQuestion.id]: value }));
    }
  }, [currentQuestion]);

  const handleNext = useCallback(async () => {
    if (!currentQuestion || !projectId) return;

    setSubmitting(true);
    setError('');
    setShowSystemFeedback({ visible: false, text: '', type: 'info' });
    try {
      const answer = answers[currentQuestion.id] || '';
      await submitAnswer(projectId, currentQuestion.id, answer);

      if (currentIndex < questions.length - 1) {
        setAnimating(true);
        setTimeout(() => {
          setCurrentIndex((i) => i + 1);
          setSelectedOption(null);
          setTextInput(answers[questions[currentIndex - 1]?.id] || '');
          setAnimating(false);
        }, 150);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '提交答案失败');
    } finally {
      setSubmitting(false);
    }
  }, [currentQuestion, currentIndex, questions.length, answers, projectId]);

  const handlePrev = () => {
    if (currentIndex > 0) {
      setAnimating(true);
      setShowSystemFeedback({ visible: false, text: '', type: 'info' });
      setTimeout(() => {
        setCurrentIndex((i) => i - 1);
        setSelectedOption(null);
        setTextInput(answers[questions[currentIndex - 1]?.id] || '');
        setAnimating(false);
      }, 150);
    }
  };

  const handleComplete = async () => {
    if (!projectId) return;
    setCompleting(true);
    setError('');
    try {
      await submitAnswer(projectId, currentQuestion!.id, answers[currentQuestion!.id] || '');
      await completeWizard(projectId);
      navigate(`/outline/${projectId}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '完成向导失败');
    } finally {
      setCompleting(false);
    }
  };

  if (loading) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📄 论文写作向导</span>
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
            <p style={{ color: COLORS.textSecondary, fontSize: '16px' }}>正在加载问题...</p>
          </div>
        </div>
      </div>
    );
  }

  if (error && questions.length === 0) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📄 论文写作向导</span>
        </div>
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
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
              onClick={loadQuestions}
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

  if (questions.length === 0) {
    return (
      <div style={PAGE_STYLE}>
        <div style={HEADER_STYLE}>
          <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📄 论文写作向导</span>
        </div>
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <p style={{ color: COLORS.textSecondary }}>暂无问题</p>
        </div>
      </div>
    );
  }

  const isLastQuestion = currentIndex === questions.length - 1;

  return (
    <div style={PAGE_STYLE}>
      <div style={HEADER_STYLE}>
        <span style={{ fontSize: '20px', fontWeight: 700, color: COLORS.primary }}>📄 论文写作向导</span>
        <div style={{ flex: 1, margin: '0 24px' }}>
          <div style={PROGRESS_BAR_CONTAINER}>
            <div style={{
              height: '100%',
              width: `${progress}%`,
              backgroundColor: COLORS.primary,
              borderRadius: '3px',
              transition: 'width 0.4s ease',
            }} />
          </div>
        </div>
        <span style={{ fontSize: '13px', color: COLORS.textSecondary, fontWeight: 600, whiteSpace: 'nowrap' }}>
          {currentIndex + 1} / {questions.length}
        </span>
      </div>

      <div style={{ flex: 1, overflowY: 'auto' }}>
        <div style={{
          maxWidth: '720px',
          margin: '0 auto',
          padding: '48px 24px',
          opacity: animating ? 0 : 1,
          transform: animating ? 'translateY(8px)' : 'translateY(0)',
          transition: 'opacity 0.15s ease, transform 0.15s ease',
        }}>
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

          <div style={{
            fontSize: '13px',
            color: COLORS.textMuted,
            marginBottom: '16px',
            fontWeight: 500,
            letterSpacing: '0.05em',
          }}>
            问题 {currentQuestion.question_number}
          </div>

          <h2 style={{
            fontSize: '28px',
            fontWeight: 700,
            color: COLORS.text,
            marginBottom: '20px',
            lineHeight: 1.4,
          }}>
            {currentQuestion.question}
          </h2>

          <div style={{
            backgroundColor: '#f0f9ff',
            borderLeft: `4px solid ${COLORS.primary}`,
            borderRadius: '0 12px 12px 0',
            padding: '16px 20px',
            marginBottom: '20px',
          }}>
            <p style={{
              fontSize: '14px',
              color: '#0369a1',
              lineHeight: 1.7,
              margin: 0,
            }}>
              💡 {currentQuestion.explanation}
            </p>
          </div>

          <div style={{
            backgroundColor: '#f8fafc',
            borderRadius: '8px',
            padding: '12px 16px',
            marginBottom: '32px',
            border: '1px dashed #cbd5e1',
          }}>
            <p style={{
              fontSize: '13px',
              color: COLORS.textMuted,
              margin: 0,
              fontStyle: 'italic',
            }}>
              💡 示例：例如&quot;我想研究在线教育的效果&quot;或&quot;关于企业数字化转型的案例分析&quot;
            </p>
          </div>

          {currentQuestion.question_type === 'text' ? (
            <div style={{ marginBottom: '32px' }}>
              <textarea
                value={textInput}
                onChange={(e) => handleTextChange(e.target.value)}
                placeholder="请输入您的回答..."
                style={{
                  width: '100%',
                  minHeight: '140px',
                  padding: '16px',
                  fontSize: '16px',
                  color: COLORS.text,
                  border: `2px solid ${COLORS.border}`,
                  borderRadius: '12px',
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
            </div>
          ) : (
            <div style={{ marginBottom: '32px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {currentQuestion.options?.map((option, idx) => {
                  const isSelected = selectedOption === option;
                  return (
                    <button
                      key={idx}
                      onClick={() => handleSelectOption(option)}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '12px',
                        width: '100%',
                        padding: '16px 20px',
                        fontSize: '16px',
                        fontWeight: isSelected ? 600 : 400,
                        color: isSelected ? COLORS.primary : COLORS.text,
                        backgroundColor: isSelected ? COLORS.optionSelected : COLORS.cardBg,
                        border: `2px solid ${isSelected ? COLORS.optionBorder : COLORS.border}`,
                        borderRadius: '12px',
                        cursor: 'pointer',
                        transition: 'all 0.15s ease',
                        textAlign: 'left',
                        fontFamily: 'inherit',
                      }}
                      onMouseEnter={(e) => {
                        if (!isSelected) {
                          e.currentTarget.style.backgroundColor = COLORS.optionHover;
                          e.currentTarget.style.borderColor = COLORS.optionBorder;
                        }
                      }}
                      onMouseLeave={(e) => {
                        if (!isSelected) {
                          e.currentTarget.style.backgroundColor = COLORS.cardBg;
                          e.currentTarget.style.borderColor = COLORS.border;
                        }
                      }}
                    >
                      <span style={{
                        width: '28px',
                        height: '28px',
                        borderRadius: '50%',
                        border: `2px solid ${isSelected ? COLORS.primary : COLORS.border}`,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '14px',
                        flexShrink: 0,
                        backgroundColor: isSelected ? COLORS.primary : '#fff',
                        color: isSelected ? '#fff' : 'transparent',
                        transition: 'all 0.15s ease',
                      }}>
                        {isSelected ? '✓' : ''}
                      </span>
                      {option}
                    </button>
                  );
                })}
              </div>

              <button
                onClick={() => handleSelectOption('__unsure__')}
                style={{
                  width: '100%',
                  padding: '16px 20px',
                  fontSize: '15px',
                  color: selectedOption === '__unsure__' ? COLORS.primary : COLORS.textSecondary,
                  backgroundColor: selectedOption === '__unsure__' ? COLORS.optionSelected : 'transparent',
                  border: `2px dashed ${selectedOption === '__unsure__' ? COLORS.optionBorder : COLORS.border}`,
                  borderRadius: '12px',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                  marginTop: '12px',
                  fontFamily: 'inherit',
                }}
                onMouseEnter={(e) => {
                  if (selectedOption !== '__unsure__') {
                    e.currentTarget.style.borderColor = COLORS.optionBorder;
                    e.currentTarget.style.color = COLORS.primary;
                  }
                }}
                onMouseLeave={(e) => {
                  if (selectedOption !== '__unsure__') {
                    e.currentTarget.style.borderColor = COLORS.border;
                    e.currentTarget.style.color = COLORS.textSecondary;
                  }
                }}
              >
                🤔 我不确定，请系统判断
              </button>
            </div>
          )}

          {showSystemFeedback.visible && (
            <div style={{
              backgroundColor: showSystemFeedback.type === 'warning' 
                ? '#fffbeb' 
                : showSystemFeedback.type === 'loading' 
                ? '#f8fafc' 
                : '#f0fdf4',
              border: `1px solid ${
                showSystemFeedback.type === 'warning' 
                  ? '#fcd34d' 
                  : showSystemFeedback.type === 'loading' 
                  ? '#e2e8f0' 
                  : '#86efac'
              }`,
              borderRadius: '12px',
              padding: '16px 20px',
              marginBottom: '32px',
            }}>
              <p style={{
                fontSize: '14px',
                color: showSystemFeedback.type === 'warning' 
                  ? '#92400e' 
                  : showSystemFeedback.type === 'loading' 
                  ? COLORS.textSecondary 
                  : '#166534',
                lineHeight: 1.7,
                margin: 0,
              }}>
                {showSystemFeedback.text}
              </p>
            </div>
          )}

          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            borderTop: `1px solid ${COLORS.border}`,
            paddingTop: '24px',
          }}>
            <button
              onClick={handlePrev}
              disabled={currentIndex === 0}
              style={{
                padding: '12px 28px',
                fontSize: '15px',
                fontWeight: 600,
                color: currentIndex === 0 ? COLORS.textMuted : COLORS.textSecondary,
                backgroundColor: 'transparent',
                border: `1px solid ${COLORS.border}`,
                borderRadius: '10px',
                cursor: currentIndex === 0 ? 'not-allowed' : 'pointer',
                transition: 'all 0.15s ease',
                fontFamily: 'inherit',
              }}
            >
              ← 上一步
            </button>

            {isLastQuestion ? (
              <button
                onClick={handleComplete}
                disabled={completing || !isAnswered}
                style={{
                  padding: '12px 32px',
                  fontSize: '15px',
                  fontWeight: 600,
                  color: '#fff',
                  backgroundColor: completing || !isAnswered ? '#93c5fd' : COLORS.primary,
                  border: 'none',
                  borderRadius: '10px',
                  cursor: completing || !isAnswered ? 'not-allowed' : 'pointer',
                  transition: 'all 0.15s ease',
                  boxShadow: completing || !isAnswered ? 'none' : '0 2px 8px rgba(26,86,219,0.25)',
                  fontFamily: 'inherit',
                }}
              >
                {completing ? '处理中...' : '生成论文大纲 🚀'}
              </button>
            ) : (
              <button
                onClick={handleNext}
                disabled={submitting || !isAnswered}
                style={{
                  padding: '12px 32px',
                  fontSize: '15px',
                  fontWeight: 600,
                  color: '#fff',
                  backgroundColor: submitting || !isAnswered ? '#93c5fd' : COLORS.primary,
                  border: 'none',
                  borderRadius: '10px',
                  cursor: submitting || !isAnswered ? 'not-allowed' : 'pointer',
                  transition: 'all 0.15s ease',
                  boxShadow: submitting || !isAnswered ? 'none' : '0 2px 8px rgba(26,86,219,0.25)',
                  fontFamily: 'inherit',
                }}
              >
                {submitting ? '保存中...' : '下一步 →'}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
