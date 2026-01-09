import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import HomePage from './pages/Home';
import CharacterLibraryPage from './pages/CharacterLibrary';
import SceneLibraryPage from './pages/SceneLibrary';
import PropLibraryPage from './pages/PropLibrary';
import ProjectWorkbenchPage from './pages/ProjectWorkbench';
import { NotificationProvider } from './contexts/NotificationContext';
import { SSEMonitor } from './components/DevTools/SSEMonitor';
import { TaskQueueMonitor } from './components/DevTools/TaskQueueMonitor';

console.log('App.tsx loaded');

// 是否显示开发者工具
const SHOW_DEV_TOOLS = import.meta.env.DEV;

function App() {
  console.log('App component rendering');
  return (
    <NotificationProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomePage />} />
          {/* 统一工作台页面 */}
          <Route path="/project/live" element={<ProjectWorkbenchPage />} />
          <Route path="/project/:projectId" element={<ProjectWorkbenchPage />} />
          {/* 角色库 */}
          <Route path="/character-library" element={<CharacterLibraryPage />} />
          {/* 场景库 */}
          <Route path="/scene-library" element={<SceneLibraryPage />} />
          {/* 道具库 */}
          <Route path="/prop-library" element={<PropLibraryPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      {/* 开发者工具 - 仅在开发模式下显示 */}
      {SHOW_DEV_TOOLS && (
        <>
          <SSEMonitor />
          <TaskQueueMonitor />
        </>
      )}
    </NotificationProvider>
  );
}

export default App;

