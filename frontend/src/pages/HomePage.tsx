import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createProject } from '../services/api';

const COLORS = {
  primary: '#1a56db',
  primaryHover: '#1e40af',
  bg: '#f8fafc',
  cardBg: '#ffffff',
  text: '#1e293b',
  textSecondary: '#64748b',
  textMuted: '#94a3b8',
  border: '#e2e8f0',
  accent: '#3b82f6',
  success: '#10b981',
  warning: '#f59e0b',
};

const NAV_STYLE: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  padding: '16px 40px',
  backgroundColor: '#ffffff',
  borderBottom: '1px solid #e2e8f0',
};

const LOGO_STYLE: React.CSSProperties = {
  fontSize: '20px',
  fontWeight: 700,
  color: COLORS.primary,
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
};

const FOOTER_STYLE: React.CSSProperties = {
  textAlign: 'center',
  padding: '32px 40px',
  color: COLORS.textMuted,
  fontSize: '14px',
  borderTop: `1px solid ${COLORS.border}`,
  marginTop: '80px',
};

export function HomePage() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleStart = async () => {
    setLoading(true);
    setError('');
    try {
      const project = await createProject();
      navigate(`/wizard/${project.id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '创建项目失败，请检查后端服务是否启动');
    } finally {
      setLoading(false);
    }
  };

  const handleComingSoon = () => {
    alert('敬请期待！该功能正在开发中...');
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <nav style={NAV_STYLE}>
        <div style={LOGO_STYLE}>
          <span style={{ fontSize: '28px' }}>📄</span>
          <span>中文期刊论文自动写作系统</span>
        </div>
        <div style={{ display: 'flex', gap: '24px', fontSize: '14px', color: COLORS.textSecondary }}>
          <span style={{ cursor: 'pointer' }}>关于</span>
          <span style={{ cursor: 'pointer' }}>帮助</span>
        </div>
      </nav>

      <main style={{ flex: 1, maxWidth: '900px', margin: '0 auto', padding: '60px 40px 0', width: '100%' }}>
        <div style={{ textAlign: 'center', marginBottom: '60px' }}>
          <h1 style={{
            fontSize: '48px',
            fontWeight: 800,
            color: COLORS.text,
            marginBottom: '24px',
            lineHeight: 1.3,
            letterSpacing: '-0.02em',
          }}>
            我要写一篇论文
          </h1>
          <p style={{
            fontSize: '18px',
            color: COLORS.textSecondary,
            maxWidth: '600px',
            margin: '0 auto 48px',
            lineHeight: 1.8,
          }}>
            系统会引导您完成简单的问答，自动生成专业的期刊论文初稿。
            最快 5 分钟即可完成一篇完整的学术论文。
          </p>

          {error && (
            <div style={{
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              borderRadius: '8px',
              padding: '12px 20px',
              color: '#dc2626',
              fontSize: '14px',
              marginBottom: '24px',
              maxWidth: '480px',
              margin: '0 auto 24px',
            }}>
              {error}
            </div>
          )}

          <button
            onClick={handleStart}
            disabled={loading}
            style={{
              backgroundColor: loading ? '#93c5fd' : COLORS.primary,
              color: '#ffffff',
              border: 'none',
              borderRadius: '14px',
              padding: '20px 64px',
              fontSize: '20px',
              fontWeight: 700,
              cursor: loading ? 'not-allowed' : 'pointer',
              transition: 'all 0.2s ease',
              boxShadow: '0 6px 20px rgba(26, 86, 219, 0.35)',
              letterSpacing: '0.02em',
            }}
            onMouseEnter={(e) => {
              if (!loading) e.currentTarget.style.backgroundColor = COLORS.primaryHover;
              if (!loading) e.currentTarget.style.transform = 'translateY(-2px)';
            }}
            onMouseLeave={(e) => {
              if (!loading) e.currentTarget.style.backgroundColor = COLORS.primary;
              if (!loading) e.currentTarget.style.transform = 'translateY(0)';
            }}
          >
            {loading ? '正在创建项目...' : '开始写论文 🚀'}
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '20px', marginBottom: '40px' }}>
          <div 
            style={{
              backgroundColor: COLORS.cardBg,
              border: `1px solid ${COLORS.border}`,
              borderRadius: '14px',
              padding: '24px',
              textAlign: 'center',
              opacity: 0.5,
              cursor: 'not-allowed',
              transition: 'all 0.2s ease',
            }}
            onClick={handleComingSoon}
          >
            <div style={{ fontSize: '40px', marginBottom: '12px' }}>🧑‍🔬</div>
            <h3 style={{ fontSize: '18px', fontWeight: 700, color: COLORS.text, marginBottom: '8px' }}>
              专家模式
            </h3>
            <p style={{ fontSize: '13px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
              即将推出，适合有经验的研究者
            </p>
          </div>

          <div 
            style={{
              backgroundColor: COLORS.cardBg,
              border: `1px solid ${COLORS.border}`,
              borderRadius: '14px',
              padding: '24px',
              textAlign: 'center',
              opacity: 0.5,
              cursor: 'not-allowed',
              transition: 'all 0.2s ease',
            }}
            onClick={handleComingSoon}
          >
            <div style={{ fontSize: '40px', marginBottom: '12px' }}>🔧</div>
            <h3 style={{ fontSize: '18px', fontWeight: 700, color: COLORS.text, marginBottom: '8px' }}>
              仅工具模式
            </h3>
            <p style={{ fontSize: '13px', color: COLORS.textSecondary, lineHeight: 1.6 }}>
              开发中，敬请期待
            </p>
          </div>
        </div>
      </main>

      <footer style={FOOTER_STYLE}>
        <p>© 2024 中文期刊论文自动写作系统 · 仅供学术研究参考使用</p>
      </footer>
    </div>
  );
}
