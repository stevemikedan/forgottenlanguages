import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import PostList from './pages/PostList';
import PostDecoder from './pages/PostDecoder';
import DictionaryBrowser from './pages/DictionaryBrowser';
import FrequencyAnalysis from './pages/FrequencyAnalysis';
import TokenContextView from './pages/TokenContextView';
import './App.css';

function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-gray-950 text-gray-100">
        <nav className="bg-gray-900 border-b border-gray-800 px-6 py-3 flex items-center gap-6">
          <h1 className="text-lg font-bold tracking-wider text-amber-400 mr-4">
            STONEBREAKER
          </h1>
          <NavLink to="/" end className={({ isActive }) =>
            `text-sm px-3 py-1 rounded transition ${isActive ? 'bg-gray-800 text-amber-300' : 'text-gray-400 hover:text-gray-200'}`
          }>Dashboard</NavLink>
          <NavLink to="/posts" className={({ isActive }) =>
            `text-sm px-3 py-1 rounded transition ${isActive ? 'bg-gray-800 text-amber-300' : 'text-gray-400 hover:text-gray-200'}`
          }>Posts</NavLink>
          <NavLink to="/dictionary" className={({ isActive }) =>
            `text-sm px-3 py-1 rounded transition ${isActive ? 'bg-gray-800 text-amber-300' : 'text-gray-400 hover:text-gray-200'}`
          }>Dictionary</NavLink>
          <NavLink to="/dictionary/frequency" className={({ isActive }) =>
            `text-sm px-3 py-1 rounded transition ${isActive ? 'bg-gray-800 text-amber-300' : 'text-gray-400 hover:text-gray-200'}`
          }>Frequency</NavLink>
        </nav>
        <main className="max-w-7xl mx-auto px-4 py-6">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/posts" element={<PostList />} />
            <Route path="/posts/:id" element={<PostDecoder />} />
            <Route path="/dictionary" element={<DictionaryBrowser />} />
            <Route path="/dictionary/frequency" element={<FrequencyAnalysis />} />
            <Route path="/tokens/:token" element={<TokenContextView />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
