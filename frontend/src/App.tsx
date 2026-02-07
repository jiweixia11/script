import { Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import HomePage from './pages/HomePage';
import ScriptListPage from './pages/ScriptListPage';
import ScriptDetailPage from './pages/ScriptDetailPage';
import ScriptStructurePage from './pages/ScriptStructurePage';
import SceneEditPage from './pages/SceneEditPage';
import CharactersPage from './pages/CharactersPage';
import GeneratorsPage from './pages/GeneratorsPage';
import LLMConfigPage from './pages/LLMConfigPage';

function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="scripts" element={<ScriptListPage />} />
        <Route path="scripts/:id" element={<ScriptDetailPage />} />
        <Route path="scripts/:scriptId/structure" element={<ScriptStructurePage />} />
        <Route path="scripts/:scriptId/scenes/:sceneId" element={<SceneEditPage />} />
        <Route path="scripts/:scriptId/characters" element={<CharactersPage />} />
        <Route path="generators" element={<GeneratorsPage />} />
        <Route path="llm-config" element={<LLMConfigPage />} />
      </Route>
    </Routes>
  );
}

export default App;

