import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import HomePage from './pages/Home';
import ExecutionDetailPage from './pages/ExecutionDetail';

console.log('App.tsx loaded');

function App() {
  console.log('App component rendering');
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/execution/live" element={<ExecutionDetailPage />} />
        <Route path="/execution/:executionId" element={<ExecutionDetailPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;

