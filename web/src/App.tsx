// WHAT: the site frame: top bar and the three pages. HashRouter puts the page in the URL after "#", e.g. /#/replay/9590,
//       so the static host needs no special settings.
import { HashRouter, Link, Route, Routes } from 'react-router-dom' // Page switching.
import Home from './pages/Home' // Season and race list.
import Replay from './pages/Replay' // One race replay.
import CoreResult from './pages/CoreResult' // The ML result.
import Compare from './pages/Compare' // Phase 10: driver compare.
import Corners from './pages/Corners' // Phase 11: corner analysis.
import Ideal from './pages/Ideal' // Phase 12: ideal lap builder.
import Degradation from './pages/Degradation' // Phase 13: tyre degradation.
import Battles from './pages/Battles' // Phase 15: battle detector.
import Weather from './pages/Weather' // Phase 16: weather & track evolution.
import Season from './pages/Season' // Phase 17: season dashboard.
import Anomalies from './pages/Anomalies' // Phase 18: lap anomaly finder.
import PitWhatIf from './pages/PitWhatIf' // Phase 19: pit what-if.
import Recap from './pages/Recap' // Phase 20: AI race recap.
import Ask from './pages/Ask' // Phase 21: ask the data.

export default function App() { // The whole site.
  return (
    <HashRouter>
      <header className="sticky top-0 z-10 flex items-center gap-4 border-b border-zinc-800 bg-pit/95 px-4 py-3 backdrop-blur"> {/* Top bar. */}
        <Link to="/" className="font-black tracking-tight"> {/* Logo, links home. */}
          <span className="text-hammer">HAMMER</span> TIME {/* Red + white wordmark. */}
        </Link>
        <nav className="ml-auto flex gap-4 text-sm text-zinc-400"> {/* Page links on the right. */}
          <Link to="/" className="hover:text-white">Races</Link>
          <Link to="/season" className="hover:text-white">Season</Link>
          <Link to="/ask" className="hover:text-white">Ask</Link>
          <Link to="/results" className="hover:text-white">Core result</Link>
        </nav>
      </header>
      <main className="mx-auto max-w-6xl p-4"> {/* Page area, centred, at most ~1150 px wide. */}
        <Routes> {/* Which page for which URL. */}
          <Route path="/" element={<Home />} />
          <Route path="/replay/:key" element={<Replay />} />
          <Route path="/results" element={<CoreResult />} />
          <Route path="/compare/:key" element={<Compare />} />
          <Route path="/corners/:key" element={<Corners />} />
          <Route path="/ideal/:key" element={<Ideal />} />
          <Route path="/tyres/:key" element={<Degradation />} />
          <Route path="/battles/:key" element={<Battles />} />
          <Route path="/weather/:key" element={<Weather />} />
          <Route path="/season" element={<Season />} /> {/* Newest season. */}
          <Route path="/season/:year" element={<Season />} />
          <Route path="/anomalies/:key" element={<Anomalies />} />
          <Route path="/pit/:key" element={<PitWhatIf />} />
          <Route path="/recap/:key" element={<Recap />} />
          <Route path="/ask" element={<Ask />} />
        </Routes>
      </main>
    </HashRouter>
  )
}
