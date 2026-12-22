import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Layout } from './components/layout/Layout';
import { DashboardPage } from './pages/Dashboard';
import { InterviewSetupPage } from './pages/InterviewSetup';
import { InterviewRoomPage } from './pages/InterviewRoom';
import { InterviewCompletionPage } from './pages/InterviewCompletion';
import { InterviewReportPage } from './pages/InterviewReport';
import { HistoryPage } from './pages/History';
import { ProgressPage } from './pages/Progress';
import { SettingsPage } from './pages/Settings';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/interview/new" element={<InterviewSetupPage />} />
          <Route path="/interview/:id" element={<InterviewRoomPage />} />
          <Route path="/interview/:id/complete" element={<InterviewCompletionPage />} />
          <Route path="/interview/:id/report" element={<InterviewReportPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/progress" element={<ProgressPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
};

export default App;
