import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import HomePage from './pages/Home';
import CharacterLibraryPage from './pages/CharacterLibrary';
import SceneLibraryPage from './pages/SceneLibrary';
import PropLibraryPage from './pages/PropLibrary';
import ProjectWorkbenchPage from './pages/ProjectWorkbench';
import { NotificationProvider } from './contexts/NotificationContext';
import { PageContextProvider, usePageContextOptional } from './contexts/PageContext';
import { SSEMonitor } from './components/DevTools/SSEMonitor';
import { TaskQueueMonitor } from './components/DevTools/TaskQueueMonitor';


// 是否显示开发者工具
const SHOW_DEV_TOOLS = import.meta.env.DEV;

// 开发者工具容器 - 在 editor tab 时隐藏
function DevToolsContainer() {
  const pageContext = usePageContextOptional();
  
  // 如果当前在 editor tab，不显示开发者工具
  if (pageContext?.context?.tab === 'editor') {
    return null;
  }
  
  return (
    <>
      <SSEMonitor />
      <TaskQueueMonitor />
    </>
  );
}

function App() {
  return (
    <NotificationProvider>
      <PageContextProvider>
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
        {/* 开发者工具 - 仅在开发模式下显示，editor tab 时隐藏 */}
        {SHOW_DEV_TOOLS && <DevToolsContainer />}
      </PageContextProvider>
    </NotificationProvider>
  );
}

export default App;

