import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import PostList from './pages/PostList'
import DecoderWorkbench from './pages/DecoderWorkbench'
import DictionaryBrowser from './pages/DictionaryBrowser'
import VariantExplorer from './pages/VariantExplorer'
import VariantDetail from './pages/VariantDetail'
import FrequencyAnalysis from './pages/FrequencyAnalysis'
import TokenContext from './pages/TokenContext'
import StonesBrowser from './pages/StonesBrowser'
import Settings from './pages/Settings'

function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/variants" element={<VariantExplorer />} />
        <Route path="/variants/:name" element={<VariantDetail />} />
        <Route path="/posts" element={<PostList />} />
        <Route path="/posts/:id" element={<DecoderWorkbench />} />
        <Route path="/dictionary" element={<DictionaryBrowser />} />
        <Route path="/dictionary/:variant" element={<DictionaryBrowser />} />
        <Route path="/frequency/:variant" element={<FrequencyAnalysis />} />
        <Route path="/tokens/:variant/:token" element={<TokenContext />} />
        <Route path="/stones" element={<StonesBrowser />} />
        <Route path="/stones/:id" element={<StonesBrowser />} />
        <Route path="/settings" element={<Settings />} />
      </Routes>
    </Layout>
  )
}

export default App
