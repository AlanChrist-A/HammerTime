// WHAT: the site frame: the programme's masthead, every page, and the colophon at the foot. HashRouter puts the page in
//       the URL after "#", e.g. /#/replay/9590, so the static host needs no special settings.
import { HashRouter, Link, NavLink, Route, Routes } from 'react-router-dom' // Page switching; NavLink knows if it is active.
import Home from './pages/Home' // The cover: live replay, season timetable, race index.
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
import NotFound from './pages/NotFound' // Any address that is not a page.
import { Folio } from './components/ui' // The page number in the margin.

const NAV = [['/', 'Races'], ['/season', 'Season'], ['/results', 'The result'], ['/ask', 'Ask']] // Masthead links.

export default function App() { // The whole site.
  return ( // What the site shows:
    <HashRouter>{/* Routing by the part of the URL after #. */}
      <header className="sticky top-0 z-20 bg-black px-5 lg:px-10">{/* The masthead stays at the top on solid black. */}
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-6 gap-y-2 py-3">{/* One row (two on phones): name, issue line, links. */}
          <Link to="/" className="display shrink-0 whitespace-nowrap text-[1.9rem] leading-none"> {/* Wordmark, links home. */}
            Hammer<span className="text-hammer">·</span>Time{/* The name with a red spot between the words. */}
          </Link>{/* End: wordmark, links home. */}
          <span className="label hidden xl:block">Unofficial race programme · Formula 1 · 2000 to now</span>{/* The issue line; hidden on small laptops so the masthead stays on one row. */}
          <nav className="flex w-full gap-5 text-[13px] font-medium uppercase tracking-[0.12em] sm:ml-auto sm:w-auto sm:gap-7"> {/* Page links. */}
            {NAV.map(([to, name]) => ( // One link per page in NAV.
              <NavLink key={to} to={to} end={to === '/'} // A link that knows when its page is open.
                className={({ isActive }) => `whitespace-nowrap py-1 ${isActive ? 'text-ink underline decoration-hammer decoration-2 underline-offset-[6px]' : 'text-neutral-400 hover:text-ink'}`}>{/* Open page: red underline. */}
                {name}{/* The link text. */}
              </NavLink> // End: a link that knows when its page is open.
            ))}
          </nav>{/* End: page links. */}
        </div>{/* End: one row (two on phones). */}
        <div className="mx-auto max-w-[1440px] border-t-2 border-ink pt-[3px]"><div className="border-t border-ink" /></div>{/* A double rule, like a printed masthead. */}
      </header>{/* End: the masthead stays at the top on solid black. */}
      <main className="mx-auto max-w-[1440px] px-5 py-8 lg:px-10"> {/* The page area. */}
        <Routes> {/* Which page for which URL. */}
          <Route path="/" element={<Home />} />{/* Home: the cover. */}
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
          <Route path="*" element={<NotFound />} />{/* Anything else: the 404 page. */}
        </Routes>{/* End: which page for which URL. */}
      </main>{/* End: the page area. */}
      <Folio />{/* Page number in the right margin. */}
      <footer className="mx-auto max-w-[1440px] px-5 pb-10 lg:px-10"> {/* The colophon, like the back page of a programme. */}
        <div className="grid gap-6 border-t-2 border-ink pt-5 text-xs leading-relaxed text-neutral-500 md:grid-cols-3">{/* Three short columns. */}
          <p>Data: <a className="underline hover:text-ink" href="https://openf1.org">OpenF1</a> (2023 on) and <a className="underline hover:text-ink" href="https://github.com/jolpica/jolpica-f1">Jolpica</a> (2000 on), both CC BY-NC-SA 4.0; 2018–2022 from <a className="underline hover:text-ink" href="https://huggingface.co/datasets/Igor-Moreira/f1-lab-data">f1-lab-data</a>, built from <a className="underline hover:text-ink" href="https://github.com/TracingInsights">TracingInsights</a>. Old track layouts by <a className="underline hover:text-ink" href="https://github.com/julesr0y/f1-circuits-svg">julesr0y</a> (CC BY 4.0). Corner numbers from MultiViewer.</p>{/* Credits. */}
          <p>An unofficial fan project. Not associated with Formula 1 or any team. Car positions on the map are estimated from lap timing.</p>{/* What this is not. */}
          <p>Built by AlanChrist-A. <a className="underline hover:text-ink" href="https://github.com/AlanChrist-A/HammerTime">Source code on GitHub</a>. <a className="underline hover:text-ink" href="/tables/">How the data tables are built</a>.</p>{/* Who, where, and the dbt docs page. */}
        </div>{/* End: three short columns. */}
      </footer>{/* End: the colophon, like the back page of a programme. */}
    </HashRouter> // End: routing by the part of the URL after #.
  )
}
