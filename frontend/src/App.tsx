import { HashRouter, Routes, Route, Navigate } from 'react-router-dom';
import { lazy, Suspense } from 'react';
import HomePage from './pages/Home';
import CharacterLibraryPage from './pages/CharacterLibrary';
import SceneLibraryPage from './pages/SceneLibrary';
import PropLibraryPage from './pages/PropLibrary';
import ProjectWorkbenchPage from './pages/ProjectWorkbench';

// 懒加载 TTS Agent 页面
const TTSAgentPage = lazy(() => import('./pages/TTSAgent'));
import { NotificationProvider } from './contexts/NotificationContext';
import { PageContextProvider, usePageContextOptional } from './contexts/PageContext';
import { PublicCharacterAgentProvider } from './contexts/PublicCharacterAgentContext';
import { PublicPropAgentProvider, PublicSceneAgentProvider } from './contexts/PublicLibraryAgentContext';
import { OnboardingProvider } from './components/Onboarding';
import { SSEMonitor } from './components/DevTools/SSEMonitor';
import { TaskQueueMonitor } from './components/DevTools/TaskQueueMonitor';

// 懒加载详情页
const CharacterDetailPage = lazy(() => import('./pages/CharacterLibrary/CharacterDetail'));

// 加载占位
const LoadingFallback = () => (
  <div className="h-screen w-screen bg-[#0a0a0c] flex items-center justify-center">
    <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-indigo-500" />
  </div>
);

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
    <OnboardingProvider>
      <NotificationProvider>
        <PageContextProvider>
          <HashRouter>
            <Suspense fallback={<LoadingFallback />}>
              <PublicCharacterAgentProvider>
              <PublicPropAgentProvider>
              <PublicSceneAgentProvider>
                <Routes>
                  <Route path="/" element={<HomePage />} />
                  {/* 统一工作台页面 */}
                  <Route path="/project/live" element={<ProjectWorkbenchPage />} />
                  <Route path="/project/:projectId" element={<ProjectWorkbenchPage />} />
                  {/* 角色库 - 共享智能体会话 */}
                  <Route path="/character-library" element={<CharacterLibraryPage />} />
                  <Route path="/character-library/:characterId" element={<CharacterDetailPage />} />
                  {/* 场景库 */}
                  <Route path="/scene-library" element={<SceneLibraryPage />} />
                  {/* 道具库 */}
                  <Route path="/prop-library" element={<PropLibraryPage />} />
                  {/* TTS Agent - 语音合成 */}
                  <Route path="/tts-agent" element={<TTSAgentPage />} />
                  <Route path="/tts-agent/:sessionId" element={<TTSAgentPage />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </PublicSceneAgentProvider>
              </PublicPropAgentProvider>
              </PublicCharacterAgentProvider>
            </Suspense>
          </HashRouter>
          {/* 开发者工具 - 仅在开发模式下显示，editor tab 时隐藏 */}
          {SHOW_DEV_TOOLS && <DevToolsContainer />}
        </PageContextProvider>
      </NotificationProvider>
    </OnboardingProvider>
  );
}

export default App;
