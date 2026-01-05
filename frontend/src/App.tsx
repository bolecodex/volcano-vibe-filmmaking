import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import HomePage from './pages/Home';
import CharacterLibraryPage from './pages/CharacterLibrary';
import ProjectWorkbenchPage from './pages/ProjectWorkbench';

console.log('App.tsx loaded');

function App() {
  console.log('App component rendering');
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        {/* 统一工作台页面 */}
        <Route path="/project/live" element={<ProjectWorkbenchPage />} />
        <Route path="/project/:projectId" element={<ProjectWorkbenchPage />} />
        {/* 角色库 */}
        <Route path="/character-library" element={<CharacterLibraryPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;

