import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import HomePage from './pages/Home';
import WorkspacePage from './pages/Workspace';
import TaskProgressPage from './pages/TaskProgress';
import NovelAnalyzerPage from './pages/NovelAnalyzer';
import ExecutionDetailPage from './pages/ExecutionDetail';

console.log('App.tsx loaded');

function App() {
  console.log('App component rendering');
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/workspace" element={<WorkspacePage />} />
        <Route path="/task-progress" element={<TaskProgressPage />} />
        <Route path="/novel-analyzer" element={<NovelAnalyzerPage />} />
        <Route path="/execution/:executionId" element={<ExecutionDetailPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;

