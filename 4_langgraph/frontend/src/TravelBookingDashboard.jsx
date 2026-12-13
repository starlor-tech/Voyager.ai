import React, { useState, useEffect, useCallback } from 'react';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const POPULAR_ROUTES = [
  { origin: 'Kolkata', destination: 'Lucknow', budget: 20000, tag: 'Heritage & Culinary' },
  { origin: 'Delhi', destination: 'Goa', budget: 35000, tag: 'Beach Escape' },
  { origin: 'Mumbai', destination: 'Jaipur', budget: 28000, tag: 'Royal Weekend' },
  { origin: 'Bengaluru', destination: 'Manali', budget: 45000, tag: 'Mountain Retreat' },
];

const CRITERIA_PRESETS = [
  'Cheapest flight + train comparison & best hotel deal links',
  'Pet-friendly stays & direct flights only',
  'Family-friendly with kids & free breakfast',
  'Strictly within total budget with local transit',
];

function FormattedItinerary({ markdown }) {
  const renderInline = (text) => {
    const linkRegex = /\[([^\]]+)\]\(([^)]+)\)/g;
    const parts = [];
    let lastIndex = 0;
    let match;

    while ((match = linkRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push(text.slice(lastIndex, match.index));
      }
      const href = match[2].startsWith('/go/book') ? `${API_BASE}${match[2]}` : match[2];
      parts.push(
        <a
          key={match.index}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 bg-gradient-to-r from-orange-500 to-amber-500 hover:from-orange-600 hover:to-amber-600 text-white font-bold text-xs px-3 py-1.5 rounded-lg shadow-sm mx-1 no-underline transition"
        >
          {match[1]} ↗
        </a>
      );
      lastIndex = linkRegex.lastIndex;
    }
    if (lastIndex < text.length) {
      parts.push(text.slice(lastIndex));
    }
    return parts;
  };

  return (
    <div className="space-y-2.5 text-slate-700 text-sm leading-relaxed">
      {markdown.split('\n').map((line, idx) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={idx} className="h-2" />;
        if (trimmed.startsWith('### ')) {
          return (
            <h4 key={idx} className="text-base font-bold text-slate-900 pt-3">
              {trimmed.replace('### ', '')}
            </h4>
          );
        }
        if (trimmed.startsWith('## ') || /^\d+\.\s/.test(trimmed)) {
          return (
            <h3 key={idx} className="text-lg font-extrabold text-[#003580] pt-4 pb-1 border-b border-slate-100">
              {trimmed.replace(/^##\s*/, '')}
            </h3>
          );
        }
        if (trimmed.startsWith('|')) {
          if (/^\|[\s-:|]+\|$/.test(trimmed)) return null;
          const cells = trimmed.split('|').filter(Boolean).map((c) => c.trim());
          return (
            <div key={idx} className="grid grid-cols-4 gap-2 bg-slate-50 p-2.5 rounded-lg border border-slate-200/70 text-xs">
              {cells.map((cell, cIdx) => (
                <div key={cIdx} className={cIdx === 0 ? 'font-bold text-slate-900' : ''}>
                  {renderInline(cell)}
                </div>
              ))}
            </div>
          );
        }
        return (
          <p key={idx} className="text-slate-700">
            {renderInline(trimmed.replace(/\*\*/g, ''))}
          </p>
        );
      })}
    </div>
  );
}

export default function TravelBookingDashboard({ token, onLogout }) {
  const [activeFeature, setActiveFeature] = useState('compare'); // 'compare' | 'nearby' | 'planner'
  const [tripType, setTripType] = useState('round_trip'); // 'round_trip' | 'one_way'
  const [showTravelerPopover, setShowTravelerPopover] = useState(false);
  const [showWatchesModal, setShowWatchesModal] = useState(false);
  const [activeWatches, setActiveWatches] = useState([]);

  const [form, setForm] = useState({
    origin: 'Kolkata',
    destination: 'Lucknow',
    departDate: '2027-01-23',
    returnDate: '2027-01-30',
    adults: 1,
    children: 0,
    pets: 0,
    budget: 20000,
    successCriteria:
      'Compare cheapest flights, trains, and best-value hotel deals with direct platform links within budget',
  });

  const [nearbyForm, setNearbyForm] = useState({
    currentLocation: 'Lucknow Charbagh Railway Station',
    interest: 'both',
    radiusKm: 10,
  });

  const [resultsByFeature, setResultsByFeature] = useState(() => {
    try {
      const saved = sessionStorage.getItem('voyager_feature_results');
      return saved ? JSON.parse(saved) : {};
    } catch {
      return {};
    }
  });

  const activeResult = resultsByFeature[activeFeature] || null;
  const resultMarkdown = activeResult?.markdown || '';
  const resultTitle = activeResult?.title || '';
  const evaluationInfo = activeResult?.evaluationInfo || null;
  const cacheHit = Boolean(activeResult?.cacheHit);

  const [loading, setLoading] = useState(false);
  const [actionBusy, setActionBusy] = useState('');

  const authHeaders = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`,
  };

  const fetchWatches = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/watch-price`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        onLogout();
        return;
      }
      if (res.ok) {
        const data = await res.json();
        setActiveWatches(data.watches || []);
      }
    } catch {
      // Ignore silent background fetch errors
    }
  }, [token, onLogout]);

  useEffect(() => {
    fetchWatches();
  }, [fetchWatches]);

  const removeWatch = async (watchId) => {
    const res = await fetch(`${API_BASE}/watch-price/${watchId}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      setActiveWatches((prev) => prev.filter((w) => w.id !== watchId));
    }
  };

  const handleLogoutClick = () => {
    try {
      sessionStorage.removeItem('voyager_feature_results');
    } catch {
      // Ignore storage access errors
    }
    onLogout();
  };

  const travelerSummary = () => {
    const parts = [`${form.adults} Adult${form.adults > 1 ? 's' : ''}`];
    if (form.children > 0) parts.push(`${form.children} Child${form.children > 1 ? 'ren' : ''}`);
    if (form.pets > 0) parts.push(`${form.pets} Pet${form.pets > 1 ? 's' : ''}`);
    return parts.join(', ');
  };

  const swapCities = () => {
    setForm((prev) => ({ ...prev, origin: prev.destination, destination: prev.origin }));
  };

  const useBrowserGPS = () => {
    if (!navigator.geolocation) {
      alert('Geolocation is not supported by your browser.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = `${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)}`;
        setNearbyForm((prev) => ({ ...prev, currentLocation: coords }));
      },
      () => alert('Location permission denied. You can type any station, airport, or landmark manually.')
    );
  };

  const executeAgentQuery = async (prompt, criteria, displayTitle) => {
    const targetFeature = activeFeature;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          message: prompt,
          success_criteria: criteria,
        }),
      });
      if (res.status === 401) {
        onLogout();
        return;
      }
      const data = await res.json();

      setResultsByFeature((prev) => {
        const updated = {
          ...prev,
          [targetFeature]: {
            title: displayTitle,
            markdown: data.reply || 'No results returned.',
            cacheHit: Boolean(data.cache_hit),
            evaluationInfo: {
              criteria: data.success_criteria || criteria,
              feedback: data.evaluator_feedback || 'Verified against your criteria.',
              met: data.criteria_met !== false,
            },
          },
        };
        try {
          sessionStorage.setItem('voyager_feature_results', JSON.stringify(updated));
        } catch {
          // Ignore storage quota limits
        }
        return updated;
      });
    } catch {
      alert(`Unable to reach backend server at ${API_BASE}.`);
    } finally {
      setLoading(false);
    }
  };

  const handleMainSearch = async (e) => {
    e.preventDefault();
    const isRoundTrip = tripType === 'round_trip';
    const datePhrase = isRoundTrip
      ? `Round-Trip departing ${form.departDate} and returning ${form.returnDate}`
      : `One-Way departing ${form.departDate}`;

    const petNote =
      form.pets > 0
        ? `Traveling with ${form.pets} pet(s) — highlight pet-friendly hotels and airline/IRCTC pet travel rules.`
        : '';
    const childNote =
      form.children > 0
        ? `Includes ${form.children} child(ren) — account for child fares and family room occupancy.`
        : '';

    if (activeFeature === 'compare') {
      const prompt = `Compare travel and hotel deals from ${form.origin} to ${form.destination} (${datePhrase}) for ${travelerSummary()} within a total budget of INR ${form.budget}. Show: (1) Both Flight options (${isRoundTrip ? 'round-trip' : 'one-way'}) and Indian Railways Train fares with cheapest deals highlighted, (2) Hotel comparisons across Booking.com, Agoda, and Expedia with direct platform booking links, and (3) Total budget fit. ${petNote} ${childNote}`;
      await executeAgentQuery(
        prompt,
        form.successCriteria,
        `${form.origin} → ${form.destination} (${isRoundTrip ? 'Round Trip' : 'One Way'} • ${travelerSummary()})`
      );
    } else {
      const prompt = `Create a complete end-to-end AI travel & tour plan from ${form.origin} to ${form.destination} (${datePhrase}) for ${travelerSummary()} with a total budget of INR ${form.budget}. Include: (1) Best Flight & Train options with booking links, (2) Best-deal Hotels across platforms with booking links, (3) Day-by-day sightseeing itinerary with popular attractions, local food spots, and transit times, and (4) Complete budget breakdown. ${petNote} ${childNote}`;
      await executeAgentQuery(
        prompt,
        form.successCriteria,
        `Complete AI Trip Plan: ${form.origin} → ${form.destination} (${travelerSummary()})`
      );
    }
  };

  const handleNearbySearch = async (e) => {
    e.preventDefault();
    const focusText =
      nearbyForm.interest === 'food'
        ? 'famous local food spots, iconic eateries, and restaurants'
        : nearbyForm.interest === 'attractions'
        ? 'top tourist attractions, heritage landmarks, and sightseeing spots'
        : 'both famous local food spots/restaurants AND popular tourist attractions';

    const prompt = `I am currently at "${nearbyForm.currentLocation}". First geocode this location (if the full name fails, simplify to the area/city name), then use search_nearby_places and get_travel_info to find ${focusText} within ${nearbyForm.radiusKm} km. List 4 to 6 places per category, and for EVERY place include: (1) Name & specialty, (2) Exact distance in km from "${nearbyForm.currentLocation}", and (3) Estimated travel time and typical local auto/cab fare.`;
    const criteria = `List nearby food spots and tourist attractions around ${nearbyForm.currentLocation} with exact distance in km, travel time, and typical local transit fare for each spot.`;

    await executeAgentQuery(
      prompt,
      criteria,
      `Nearby Food & Attractions from ${nearbyForm.currentLocation}`
    );
  };

  const handleServiceAction = async (actionKey, endpoint, payload) => {
    setActionBusy(actionKey);
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify(payload),
      });
      if (res.status === 401) {
        onLogout();
        return;
      }
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        alert(err.detail || 'Action failed.');
        return;
      }
      if (endpoint.includes('download-pdf')) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${form.origin}_to_${form.destination}_Itinerary.pdf`;
        a.click();
        window.URL.revokeObjectURL(url);
      } else {
        const data = await res.json();
        alert(data.message);
        if (actionKey === 'watch') {
          fetchWatches();
        }
      }
    } finally {
      setActionBusy('');
    }
  };

  return (
    <div className="min-h-screen bg-[#F2F4F7] text-slate-900 font-sans">
      {/* Top Navigation Bar */}
      <header className="bg-[#051329] text-white sticky top-0 z-40 border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-2xl font-black tracking-tight">
              Voyager<span className="text-sky-400">AI</span>
            </span>
            <span className="hidden sm:inline-block text-[11px] bg-white/10 text-sky-200 px-2.5 py-0.5 rounded-full">
              Smart Travel, Food & Tour Assistant
            </span>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setShowWatchesModal(true)}
              className="inline-flex items-center gap-1.5 text-xs bg-white/10 hover:bg-white/20 text-sky-200 px-3.5 py-1.5 rounded-full transition cursor-pointer"
            >
              ✉️ Email Fare & Hotel Alerts
              {activeWatches.length > 0 && (
                <span className="bg-emerald-500 text-white text-[10px] font-extrabold px-1.5 py-0.2 rounded-full">
                  {activeWatches.length}
                </span>
              )}
            </button>

            <button
              onClick={handleLogoutClick}
              className="text-xs text-slate-300 hover:text-white px-3 py-1.5 rounded-lg hover:bg-white/10 transition cursor-pointer"
            >
              Logout
            </button>
          </div>
        </div>
      </header>

      {/* Active Email Price & Hotel Watches Modal */}
      {showWatchesModal && (
        <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl shadow-2xl max-w-lg w-full p-6 border border-slate-200">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div>
                <h3 className="text-base font-extrabold text-slate-900">
                  Active Email Price-Drop & Hotel Watches
                </h3>
                <p className="text-xs text-slate-500">
                  Background monitor emails your registered address when flight or hotel deals drop
                </p>
              </div>
              <button
                onClick={() => setShowWatchesModal(false)}
                className="text-slate-400 hover:text-slate-700 font-bold text-sm px-2 py-1 cursor-pointer"
              >
                ✕
              </button>
            </div>

            <div className="my-4 max-h-72 overflow-y-auto space-y-2.5">
              {activeWatches.length === 0 ? (
                <p className="text-xs text-slate-500 text-center py-6">
                  No active watches yet. Search a route and click{' '}
                  <strong>🔔 Email Price & Hotel Alerts</strong> to start tracking.
                </p>
              ) : (
                activeWatches.map((w) => (
                  <div
                    key={w.id}
                    className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="text-sm font-extrabold text-slate-900">
                        {w.origin} → {w.destination}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {w.depart_date}
                        {w.return_date ? ` to ${w.return_date}` : ' (One-Way)'} • Target Budget: ₹
                        {Number(w.target_budget).toLocaleString('en-IN')}
                      </div>
                      {w.preferences && (
                        <div className="text-[10px] text-[#006CE4] mt-0.5 truncate max-w-xs">
                          {w.preferences}
                        </div>
                      )}
                    </div>
                    <button
                      onClick={() => removeWatch(w.id)}
                      className="text-xs font-bold text-red-600 hover:bg-red-50 px-2.5 py-1.5 rounded-lg border border-red-200 cursor-pointer"
                    >
                      Stop
                    </button>
                  </div>
                ))
              )}
            </div>

            <button
              onClick={() => setShowWatchesModal(false)}
              className="w-full bg-slate-900 text-white text-xs font-bold py-2.5 rounded-xl cursor-pointer"
            >
              Close
            </button>
          </div>
        </div>
      )}

      {/* Hero Section with 3 Feature Mode Switcher */}
      <section className="bg-gradient-to-b from-[#051329] via-[#0B254E] to-[#133B7C] pt-8 pb-24 px-4 sm:px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center text-white mb-6">
            <h1 className="text-2xl sm:text-4xl font-extrabold tracking-tight">
              Compare Fares, Explore Nearby & Plan Your Entire Trip
            </h1>
            <p className="text-sky-200 text-xs sm:text-sm mt-2">
              Flights, Trains & Hotels • Live Station Food & Sightseeing Distances • Complete AI Tour Planner
            </p>
          </div>

          {/* 3 Core Feature Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-5">
            <button
              type="button"
              onClick={() => setActiveFeature('compare')}
              className={`p-4 rounded-2xl text-left border transition cursor-pointer ${
                activeFeature === 'compare'
                  ? 'bg-white text-slate-900 border-white shadow-xl'
                  : 'bg-white/10 text-white border-white/15 hover:bg-white/15'
              }`}
            >
              <div className="text-xs font-extrabold uppercase tracking-wider text-[#006CE4]">
                Step 1 • Best Fares & Stays
              </div>
              <div className="text-sm font-bold mt-0.5">✈️🚆 Flights, Trains & Hotels</div>
              <div className={`text-[11px] mt-1 ${activeFeature === 'compare' ? 'text-slate-500' : 'text-sky-200'}`}>
                One-way or round-trip deals + best booking links
              </div>
            </button>

            <button
              type="button"
              onClick={() => setActiveFeature('nearby')}
              className={`p-4 rounded-2xl text-left border transition cursor-pointer ${
                activeFeature === 'nearby'
                  ? 'bg-white text-slate-900 border-white shadow-xl'
                  : 'bg-white/10 text-white border-white/15 hover:bg-white/15'
              }`}
            >
              <div className="text-xs font-extrabold uppercase tracking-wider text-emerald-600">
                Step 2 • On-Trip Explorer
              </div>
              <div className="text-sm font-bold mt-0.5">🍜📍 Nearby Food & Tourist Spots</div>
              <div className={`text-[11px] mt-1 ${activeFeature === 'nearby' ? 'text-slate-500' : 'text-sky-200'}`}>
                Distance & travel time from your station or GPS
              </div>
            </button>

            <button
              type="button"
              onClick={() => setActiveFeature('planner')}
              className={`p-4 rounded-2xl text-left border transition cursor-pointer ${
                activeFeature === 'planner'
                  ? 'bg-white text-slate-900 border-white shadow-xl'
                  : 'bg-white/10 text-white border-white/15 hover:bg-white/15'
              }`}
            >
              <div className="text-xs font-extrabold uppercase tracking-wider text-amber-600">
                Step 3 • End-to-End Concierge
              </div>
              <div className="text-sm font-bold mt-0.5">✨ Complete AI Trip + Email Alerts</div>
              <div className={`text-[11px] mt-1 ${activeFeature === 'planner' ? 'text-slate-500' : 'text-sky-200'}`}>
                Full itinerary, email price-drop alerts & PDF export
              </div>
            </button>
          </div>

          {/* Search Card */}
          <div className="bg-white rounded-3xl shadow-2xl p-5 sm:p-7 border border-slate-200/80">
            {activeFeature === 'nearby' ? (
              <form onSubmit={handleNearbySearch}>
                <div className="flex flex-wrap items-center justify-between gap-2 pb-4 mb-5 border-b border-slate-100">
                  <div>
                    <h2 className="text-base font-extrabold text-slate-900">
                      Explore Food & Tourist Attractions Around You
                    </h2>
                    <p className="text-xs text-slate-500">
                      Enter any railway station, airport, hotel, or tap Live GPS to see exact distance & travel time
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={useBrowserGPS}
                    className="px-3.5 py-2 rounded-full bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200 text-xs font-bold transition cursor-pointer"
                  >
                    📍 Use My Live GPS Location
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
                  <div className="md:col-span-6 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      Your Current Location / Station / Landmark
                    </label>
                    <input
                      className="w-full bg-transparent font-extrabold text-sm text-slate-900 outline-none mt-1"
                      placeholder="e.g. Lucknow Charbagh Railway Station"
                      value={nearbyForm.currentLocation}
                      onChange={(e) =>
                        setNearbyForm({ ...nearbyForm, currentLocation: e.target.value })
                      }
                      required
                    />
                  </div>

                  <div className="md:col-span-4 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      What Are You Looking For?
                    </label>
                    <select
                      className="w-full bg-transparent font-bold text-sm text-slate-900 outline-none mt-1"
                      value={nearbyForm.interest}
                      onChange={(e) => setNearbyForm({ ...nearbyForm, interest: e.target.value })}
                    >
                      <option value="both">🍜 + 🏛️ Food Spots & Tourist Places</option>
                      <option value="food">🍜 Famous Local Food & Restaurants</option>
                      <option value="attractions">🏛️ Popular Tourist Places & Landmarks</option>
                    </select>
                  </div>

                  <div className="md:col-span-2 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      Max Radius (km)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={50}
                      className="w-full bg-transparent font-extrabold text-sm text-slate-900 outline-none mt-1"
                      value={nearbyForm.radiusKm}
                      onChange={(e) =>
                        setNearbyForm({ ...nearbyForm, radiusKm: Number(e.target.value) })
                      }
                    />
                  </div>
                </div>

                <div className="flex justify-center -mb-12 mt-5">
                  <button
                    type="submit"
                    disabled={loading}
                    className="bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 text-white font-black text-base tracking-wide px-12 py-3.5 rounded-full shadow-xl shadow-emerald-600/30 transition cursor-pointer"
                  >
                    {loading ? 'CALCULATING DISTANCES & TIMES...' : 'FIND NEARBY SPOTS & TIMES'}
                  </button>
                </div>
              </form>
            ) : (
              <form onSubmit={handleMainSearch}>
                <div className="flex flex-wrap items-center justify-between gap-3 pb-4 mb-5 border-b border-slate-100">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setTripType('round_trip')}
                      className={`px-4 py-1.5 rounded-full text-xs font-bold transition cursor-pointer ${
                        tripType === 'round_trip'
                          ? 'bg-[#006CE4] text-white'
                          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                      }`}
                    >
                      ⇄ Round Trip
                    </button>
                    <button
                      type="button"
                      onClick={() => setTripType('one_way')}
                      className={`px-4 py-1.5 rounded-full text-xs font-bold transition cursor-pointer ${
                        tripType === 'one_way'
                          ? 'bg-[#006CE4] text-white'
                          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                      }`}
                    >
                      → One Way
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                    <span>Quick Fill:</span>
                    {POPULAR_ROUTES.map((r) => (
                      <button
                        key={r.destination}
                        type="button"
                        onClick={() =>
                          setForm((f) => ({
                            ...f,
                            origin: r.origin,
                            destination: r.destination,
                            budget: r.budget,
                          }))
                        }
                        className="px-2.5 py-1 rounded-full bg-blue-50 text-[#006CE4] hover:bg-blue-100 font-semibold transition cursor-pointer"
                      >
                        {r.origin} → {r.destination}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Origin, Destination, Dates, Travelers (Adults/Children/Pets) & Budget */}
                <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-stretch">
                  <div className="md:col-span-2 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">From</label>
                    <input
                      className="w-full bg-transparent font-extrabold text-sm text-slate-900 outline-none mt-1"
                      value={form.origin}
                      onChange={(e) => setForm({ ...form, origin: e.target.value })}
                      required
                    />
                  </div>

                  <div className="md:col-span-1 flex items-center justify-center">
                    <button
                      type="button"
                      onClick={swapCities}
                      title="Swap Origin & Destination"
                      className="w-9 h-9 rounded-full border border-slate-200 bg-white hover:bg-blue-50 text-[#006CE4] font-bold shadow-sm flex items-center justify-center transition cursor-pointer"
                    >
                      ⇄
                    </button>
                  </div>

                  <div className="md:col-span-2 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">To</label>
                    <input
                      className="w-full bg-transparent font-extrabold text-sm text-slate-900 outline-none mt-1"
                      value={form.destination}
                      onChange={(e) => setForm({ ...form, destination: e.target.value })}
                      required
                    />
                  </div>

                  <div className="md:col-span-2 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">Departure</label>
                    <input
                      type="date"
                      className="w-full bg-transparent font-bold text-xs text-slate-900 outline-none mt-1.5"
                      value={form.departDate}
                      onChange={(e) => setForm({ ...form, departDate: e.target.value })}
                      required
                    />
                  </div>

                  <div
                    className={`md:col-span-2 border rounded-2xl p-3 transition ${
                      tripType === 'one_way'
                        ? 'border-slate-100 bg-slate-100/70 opacity-50'
                        : 'border-slate-200 hover:border-[#006CE4] bg-slate-50/50'
                    }`}
                  >
                    <label className="block text-[11px] font-bold uppercase text-slate-400">Return</label>
                    <input
                      type="date"
                      disabled={tripType === 'one_way'}
                      className="w-full bg-transparent font-bold text-xs text-slate-900 outline-none mt-1.5"
                      value={form.returnDate}
                      onChange={(e) => setForm({ ...form, returnDate: e.target.value })}
                    />
                  </div>

                  {/* Adults, Children & Pets Selector */}
                  <div className="md:col-span-2 relative border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      Travelers & Pets
                    </label>
                    <button
                      type="button"
                      onClick={() => setShowTravelerPopover((s) => !s)}
                      className="w-full text-left font-extrabold text-xs text-slate-900 mt-1.5 truncate cursor-pointer"
                    >
                      {travelerSummary()} ▾
                    </button>

                    {showTravelerPopover && (
                      <div className="absolute right-0 top-full mt-2 w-64 bg-white rounded-2xl shadow-2xl border border-slate-200 p-4 z-50 space-y-3">
                        {[
                          { key: 'adults', label: 'Adults', sub: 'Ages 12+', min: 1 },
                          { key: 'children', label: 'Children', sub: 'Ages 2–11', min: 0 },
                          { key: 'pets', label: 'Pets', sub: 'Dog / Cat carrier', min: 0 },
                        ].map((row) => (
                          <div key={row.key} className="flex items-center justify-between">
                            <div>
                              <div className="text-xs font-bold text-slate-900">{row.label}</div>
                              <div className="text-[10px] text-slate-400">{row.sub}</div>
                            </div>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  setForm((f) => ({
                                    ...f,
                                    [row.key]: Math.max(row.min, f[row.key] - 1),
                                  }))
                                }
                                className="w-7 h-7 rounded-full border border-slate-300 font-bold text-sm hover:bg-slate-100 cursor-pointer"
                              >
                                -
                              </button>
                              <span className="w-5 text-center text-xs font-extrabold">
                                {form[row.key]}
                              </span>
                              <button
                                type="button"
                                onClick={() =>
                                  setForm((f) => ({ ...f, [row.key]: f[row.key] + 1 }))
                                }
                                className="w-7 h-7 rounded-full border border-slate-300 font-bold text-sm hover:bg-slate-100 cursor-pointer"
                              >
                                +
                              </button>
                            </div>
                          </div>
                        ))}
                        <button
                          type="button"
                          onClick={() => setShowTravelerPopover(false)}
                          className="w-full bg-[#006CE4] text-white text-xs font-bold py-2 rounded-xl mt-2 cursor-pointer"
                        >
                          Done
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="md:col-span-1 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">Budget ₹</label>
                    <input
                      type="number"
                      className="w-full bg-transparent font-extrabold text-xs text-slate-900 outline-none mt-1.5"
                      value={form.budget}
                      onChange={(e) => setForm({ ...form, budget: Number(e.target.value) })}
                      required
                    />
                  </div>
                </div>

                {/* LangGraph Success Criteria Row */}
                <div className="mt-3 border border-blue-200/80 bg-blue-50/40 rounded-2xl p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                    <label className="text-[11px] font-extrabold uppercase tracking-wider text-[#003580]">
                      🎯 AI Success Criteria (Must-Meet Trip Rules)
                    </label>
                    <div className="flex flex-wrap gap-1.5">
                      {CRITERIA_PRESETS.map((preset) => (
                        <button
                          key={preset}
                          type="button"
                          onClick={() => setForm((f) => ({ ...f, successCriteria: preset }))}
                          className="text-[11px] px-2.5 py-0.5 rounded-full bg-white border border-blue-200 text-[#006CE4] hover:bg-blue-100 font-medium transition cursor-pointer"
                        >
                          + {preset}
                        </button>
                      ))}
                    </div>
                  </div>
                  <input
                    className="w-full bg-white border border-slate-200 focus:border-[#006CE4] rounded-xl px-3.5 py-2 text-xs font-medium text-slate-800 outline-none"
                    value={form.successCriteria}
                    onChange={(e) => setForm({ ...form, successCriteria: e.target.value })}
                  />
                </div>

                <div className="flex justify-center -mb-12 mt-5">
                  <button
                    type="submit"
                    disabled={loading}
                    className="bg-gradient-to-r from-[#008CFF] to-[#0052D4] hover:from-[#0077E6] hover:to-[#0044B8] text-white font-black text-base tracking-wide px-12 py-3.5 rounded-full shadow-xl shadow-blue-600/30 transition cursor-pointer"
                  >
                    {loading
                      ? 'EVALUATING & SEARCHING LIVE DEALS...'
                      : activeFeature === 'compare'
                      ? 'COMPARE FLIGHTS, TRAINS & HOTELS'
                      : 'GENERATE COMPLETE AI TRIP PLAN'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </section>

      {/* Main Output Area */}
      <main className="max-w-6xl mx-auto px-4 sm:px-6 -mt-8 pb-20">
        {resultMarkdown ? (
          <div className="bg-white rounded-3xl shadow-lg border border-slate-200 p-6 sm:p-8">
            {evaluationInfo && (
              <div
                className={`mb-5 p-4 rounded-2xl border ${
                  evaluationInfo.met
                    ? 'bg-emerald-50/80 border-emerald-200 text-emerald-900'
                    : 'bg-amber-50 border-amber-200 text-amber-900'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-extrabold uppercase tracking-wider">
                    {evaluationInfo.met ? '✅ Success Criteria Verified' : '⚠️ Partial Criteria Match'}
                  </span>
                  {cacheHit && (
                    <span className="text-[10px] font-bold uppercase bg-sky-100 text-sky-800 px-2.5 py-0.5 rounded-full">
                      ⚡ Instant Cached Route
                    </span>
                  )}
                </div>
                <p className="text-xs mt-1">
                  <strong>Criteria:</strong> {evaluationInfo.criteria}
                </p>
                <p className="text-[11px] opacity-80 mt-0.5">{evaluationInfo.feedback}</p>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-4 pb-5 mb-6 border-b border-slate-100">
              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-emerald-600">
                  Live Multi-Platform Comparison & Guidance
                </span>
                <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900">{resultTitle}</h2>
              </div>

              <div className="flex flex-wrap gap-2.5">
                <button
                  disabled={actionBusy === 'pdf'}
                  onClick={() =>
                    handleServiceAction('pdf', '/itinerary/download-pdf', {
                      trip_title: resultTitle,
                      itinerary_text: resultMarkdown,
                    })
                  }
                  className="px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-900 hover:bg-slate-800 text-white transition cursor-pointer"
                >
                  {actionBusy === 'pdf' ? 'Generating PDF...' : '📄 Download PDF'}
                </button>
                <button
                  disabled={actionBusy === 'email'}
                  onClick={() =>
                    handleServiceAction('email', '/itinerary/email', {
                      trip_title: resultTitle,
                      itinerary_text: resultMarkdown,
                    })
                  }
                  className="px-4 py-2.5 rounded-xl text-xs font-bold border border-slate-300 hover:bg-slate-50 transition cursor-pointer"
                >
                  {actionBusy === 'email' ? 'Sending...' : '✉️ Email Itinerary'}
                </button>
                {activeFeature !== 'nearby' && (
                  <button
                    disabled={actionBusy === 'watch'}
                    onClick={() =>
                      handleServiceAction('watch', '/watch-price', {
                        origin: form.origin,
                        destination: form.destination,
                        depart_date: form.departDate,
                        return_date: tripType === 'round_trip' ? form.returnDate : null,
                        booked_flight_price: form.budget,
                        hotel_budget: Math.round(form.budget * 0.45),
                        preferences: form.successCriteria,
                      })
                    }
                    className="px-4 py-2.5 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white transition cursor-pointer"
                  >
                    {actionBusy === 'watch' ? 'Activating...' : '🔔 Email Price & Hotel Alerts'}
                  </button>
                )}
              </div>
            </div>

            <FormattedItinerary markdown={resultMarkdown} />
          </div>
        ) : (
          <div className="space-y-6 pt-6">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-extrabold text-slate-900">Popular Routes & Quick Scenarios</h2>
              <span className="text-xs text-slate-500">Click any card to auto-fill</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {POPULAR_ROUTES.map((item) => (
                <div
                  key={item.destination}
                  onClick={() => {
                    setActiveFeature('compare');
                    setForm((f) => ({
                      ...f,
                      origin: item.origin,
                      destination: item.destination,
                      budget: item.budget,
                    }));
                  }}
                  className="bg-white rounded-2xl p-5 border border-slate-200 hover:border-[#006CE4] shadow-sm hover:shadow-md transition cursor-pointer"
                >
                  <span className="text-[11px] font-bold bg-blue-50 text-[#006CE4] px-2.5 py-1 rounded-full">
                    {item.tag}
                  </span>
                  <div className="text-lg font-extrabold text-slate-900 mt-3">
                    {item.origin} → {item.destination}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">Flights + Trains + Hotel Deals</div>
                  <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                    <span className="text-xs text-slate-400">Target Budget</span>
                    <span className="text-base font-black text-emerald-600">
                      ₹{item.budget.toLocaleString('en-IN')}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}