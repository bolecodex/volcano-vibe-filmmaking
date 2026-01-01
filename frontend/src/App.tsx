import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import HomePage from './pages/Home';
import ExecutionDetailPage from './pages/ExecutionDetail';
import EntityManagerPage from './pages/EntityManager';
import StoryboardEditorPage from './pages/StoryboardEditor';
import CharacterLibraryPage from './pages/CharacterLibrary';

console.log('App.tsx loaded');

function App() {
  console.log('App component rendering');
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/execution/live" element={<ExecutionDetailPage />} />
        <Route path="/execution/:executionId" element={<ExecutionDetailPage />} />
        <Route path="/entities" element={<EntityManagerPage />} />
        <Route path="/storyboard-editor" element={<StoryboardEditorPage />} />
        <Route path="/character-library" element={<CharacterLibraryPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;

