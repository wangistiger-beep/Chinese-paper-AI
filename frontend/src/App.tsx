import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { HomePage } from './pages/HomePage';
import { WizardPage } from './pages/WizardPage';
import { OutlinePage } from './pages/OutlinePage';
import { AutopilotPage } from './pages/AutopilotPage';
import { ResultPage } from './pages/ResultPage';
import MaterialUploadPage from './pages/MaterialUploadPage';

export function App() {
  return (
    <BrowserRouter>
      <div style={{ minHeight: '100vh', backgroundColor: '#f8fafc' }}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/wizard/:projectId" element={<WizardPage />} />
          <Route path="/outline/:projectId" element={<OutlinePage />} />
          <Route path="/autopilot/:projectId" element={<AutopilotPage />} />
          <Route path="/result/:projectId" element={<ResultPage />} />
          <Route path="/material/:projectId" element={<MaterialUploadPage />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}