// WHAT: the site frame: top bar and every page. HashRouter puts the page in the URL after "#", e.g. /#/replay/9590,
//       so the static host needs no special settings.
import { HashRouter, Link, NavLink, Route, Routes } from 'react-router-dom' // Page switching; NavLink knows if it is active.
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

const NAV = [['/', 'Races'], ['/season', 'Season'], ['/results', 'Core result'], ['/ask', 'Ask']] // Top bar links.

export default function App() { // The whole site.
  return (
    <HashRouter>
      <header className="sticky top-0 z-10 border-b border-line bg-black/90 backdrop-blur"> {/* Top bar; blur keeps text readable. */}
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <Link to="/" className="display shrink-0 whitespace-nowrap text-lg"> {/* Wordmark, links home; never wraps. */}
            <span className="text-hammer">HAMMER</span> TIME
          </Link>
          <nav className="ml-auto flex gap-3 text-sm sm:gap-5"> {/* Page links; the active one is white with a red underline. */}
            {NAV.map(([to, name]) => (
              <NavLink key={to} to={to} end={to === '/'}
                className={({ isActive }) => `py-1 ${isActive ? 'border-b-2 border-hammer text-white' : 'text-neutral-400 hover:text-white'}`}>
                {name}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6"> {/* Page area, centred, at most ~1150 px wide. */}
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
          <Route path="/season/:year?" element={<Season />} /> {/* No year = newest season. */}
          <Route path="/anomalies/:key" element={<Anomalies />} />
          <Route path="/pit/:key" element={<PitWhatIf />} />
          <Route path="/recap/:key" element={<Recap />} />
          <Route path="/ask" element={<Ask />} />
        </Routes>
      </main>
    </HashRouter>
  )
}
