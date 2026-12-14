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
  return ( // What the site shows:
    <HashRouter>{/* Routing by the part of the URL after #. */}
      <header className="sticky top-0 z-10 border-b border-line bg-black/90 backdrop-blur"> {/* Top bar; blur keeps text readable. */}
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">{/* One row, centred, at most 6xl wide. */}
          <Link to="/" className="display shrink-0 whitespace-nowrap text-lg"> {/* Wordmark, links home; never wraps. */}
            <span className="text-hammer">HAMMER</span> TIME{/* "HAMMER" in red, "TIME" in white. */}
          </Link>
          <nav className="ml-auto flex gap-3 text-sm sm:gap-5"> {/* Page links; the active one is white with a red underline. */}
            {NAV.map(([to, name]) => ( // One link per page in NAV.
              <NavLink key={to} to={to} end={to === '/'} // A link that knows when its page is open.
                className={({ isActive }) => `py-1 ${isActive ? 'border-b-2 border-hammer text-white' : 'text-neutral-400 hover:text-white'}`}>{/* Active: white with a red underline; others grey. */}
                {name}{/* The link text. */}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6"> {/* Page area, centred, at most ~1150 px wide. */}
        <Routes> {/* Which page for which URL. */}
          <Route path="/" element={<Home />} />{/* Home: the race list. */}
          <Route path="/replay/:key" element={<Replay />} />{/* A race replay. */}
          <Route path="/results" element={<CoreResult />} />{/* The core ML result. */}
          <Route path="/compare/:key" element={<Compare />} />{/* Two drivers' fastest laps. */}
          <Route path="/corners/:key" element={<Corners />} />{/* Corner speeds. */}
          <Route path="/ideal/:key" element={<Ideal />} />{/* Best sectors. */}
          <Route path="/tyres/:key" element={<Degradation />} />{/* Tyre wear. */}
          <Route path="/battles/:key" element={<Battles />} />{/* Close fights and passes. */}
          <Route path="/weather/:key" element={<Weather />} />{/* Weather and track grip. */}
          <Route path="/season/:year?" element={<Season />} /> {/* No year = newest season. */}
          <Route path="/anomalies/:key" element={<Anomalies />} />{/* Odd laps found by ML. */}
          <Route path="/pit/:key" element={<PitWhatIf />} />{/* Moving a pit stop. */}
          <Route path="/recap/:key" element={<Recap />} />{/* The AI race recap. */}
          <Route path="/ask" element={<Ask />} />{/* Questions in plain English (local only). */}
        </Routes>
      </main>
    </HashRouter>
  )
}
