import React, { useState, useEffect, useCallback, useMemo } from 'react';

const API_BASE = (
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  'https://voyager-ai-8rg7.onrender.com'
).replace(/\/$/, '');

const POPULAR_ROUTES = [
  { origin: 'Kolkata', destination: 'Lucknow', budgetInr: 20000, tag: 'Heritage & Culinary' },
  { origin: 'Delhi', destination: 'Goa', budgetInr: 35000, tag: 'Beach Escape' },
  { origin: 'Mumbai', destination: 'Jaipur', budgetInr: 28000, tag: 'Royal Weekend' },
  { origin: 'Bengaluru', destination: 'Manali', budgetInr: 45000, tag: 'Mountain Retreat' },
];

const CRITERIA_PRESETS = [
  'Cheapest flight + train comparison & best hotel deal links',
  'Pet-friendly stays & direct flights only',
  'Family-friendly with kids & free breakfast',
  'Strictly within total budget with local transit',
];

const CURRENCY_SYMBOLS = {
  INR: '₹',
  USD: '$',
  GBP: '£',
  EUR: '€',
  AED: 'AED ',
  SGD: 'S$',
  AUD: 'A$',
  CAD: 'C$',
  JPY: '¥',
  THB: '฿',
  MYR: 'RM ',
  SAR: 'SAR ',
};

function readStoredUserLocale() {
  try {
    const raw =
      localStorage.getItem('voyager_user') ||
      localStorage.getItem('auth_user') ||
      sessionStorage.getItem('voyager_user');
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        userId: parsed.user_id || '',
        country: parsed.country || 'India',
        currency: (parsed.currency || 'INR').toUpperCase(),
        currencySymbol:
          parsed.currency_symbol ||
          CURRENCY_SYMBOLS[(parsed.currency || 'INR').toUpperCase()] ||
          '₹',
        fxRateFromInr: Number(parsed.fx_rate_from_inr) || 1,
      };
    }
  } catch {
    // Ignore storage read errors
  }
  return {
    userId: '',
    country: 'India',
    currency: 'INR',
    currencySymbol: '₹',
    fxRateFromInr: 1,
  };
}

function buildTrackedPartnerUrl(rawUrl, source, userId = '') {
  const params = new URLSearchParams({ url: rawUrl, source });
  if (userId) params.set('user_id', userId);
  return `${API_BASE}/go/book?${params.toString()}`;
}

function sanitizeBookingHref(rawUrl, labelText) {
  const cleaned = (rawUrl || '').trim().replace(/[)>.,;]+$/, '');

  // 1. Always resolve backend redirect paths to Render API_BASE
  if (cleaned.startsWith('/go/book')) {
    return `${API_BASE}${cleaned}`;
  }
  if (cleaned.includes('/go/book?')) {
    return `${API_BASE}/go/book?${cleaned.split('/go/book?')[1]}`;
  }

  // 2. Only allow verified external domains — otherwise fall back safely
  if (cleaned.startsWith('https://') || cleaned.startsWith('http://')) {
    try {
      const parsed = new URL(cleaned);
      const allowedHosts = [
        'booking.com',
        'agoda.com',
        'klook.com',
        'kkday.com',
        'tiqets.com',
        'kiwitaxi.com',
        'welcomepickups.com',
        'localrent.com',
        'yesim.app',
        'trip.com',
        'expedia.com',
        'expedia.co.in',
        'viator.com',
        'google.com',
        'aviasales.com',
        'irctc.co.in',
      ];
      const hostAllowed = allowedHosts.some(
        (h) => parsed.hostname === h || parsed.hostname.endsWith(`.${h}`)
      );
      if (!hostAllowed) {
        return `https://www.google.com/search?q=${encodeURIComponent(labelText || 'flight booking')}`;
      }
      return parsed.toString();
    } catch {
      return `https://www.google.com/search?q=${encodeURIComponent(labelText || 'flight booking')}`;
    }
  }

  return `https://www.google.com/search?q=${encodeURIComponent(labelText || 'travel booking')}`;
}

function FormattedItinerary({ markdown }) {
  const renderInline = (text) => {
    const tokenRegex = /\[([^\]]+)\]\(([^)]+)\)|(https?:\/\/[^\s)]+)/g;
    const parts = [];
    let lastIndex = 0;
    let match;

    while ((match = tokenRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push(text.slice(lastIndex, match.index));
      }
      const isMarkdownLink = Boolean(match[1] && match[2]);
      const label = isMarkdownLink ? match[1].trim() : 'Open Deal';
      const rawHref = isMarkdownLink ? match[2] : match[3];
      const href = sanitizeBookingHref(rawHref, label);

      parts.push(
        <a
          key={match.index}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 bg-gradient-to-r from-orange-500 to-amber-500 hover:from-orange-600 hover:to-amber-600 text-white font-bold text-xs px-3 py-1.5 rounded-lg shadow-sm mx-1 no-underline transition"
        >
          {label} ↗
        </a>
      );
      lastIndex = tokenRegex.lastIndex;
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
            <h3
              key={idx}
              className="text-lg font-extrabold text-[#003580] pt-4 pb-1 border-b border-slate-100"
            >
              {trimmed.replace(/^##\s*/, '')}
            </h3>
          );
        }

        if (trimmed.startsWith('|')) {
          if (/^\|[\s-:|]+\|$/.test(trimmed)) return null;
          const cells = trimmed
            .split('|')
            .filter(Boolean)
            .map((c) => c.trim());
          return (
            <div
              key={idx}
              className="grid grid-cols-4 gap-2 bg-slate-50 p-2.5 rounded-lg border border-slate-200/70 text-xs"
            >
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

export default function TravelBookingDashboard({
  token,
  userProfile,
  onLogout,
  onRequireAuth,
}) {
  const isAuthenticated = Boolean(token);

  const locale = useMemo(() => {
    const stored = readStoredUserLocale();
    if (userProfile && typeof userProfile === 'object') {
      const curr = (userProfile.currency || stored.currency || 'INR').toUpperCase();
      return {
        userId: userProfile.user_id || stored.userId,
        country: userProfile.country || stored.country || 'India',
        currency: curr,
        currencySymbol:
          userProfile.currency_symbol ||
          CURRENCY_SYMBOLS[curr] ||
          stored.currencySymbol ||
          '₹',
        fxRateFromInr: Number(userProfile.fx_rate_from_inr) || stored.fxRateFromInr || 1,
      };
    }
    return stored;
  }, [userProfile, token]);

  const convertFromInr = useCallback(
    (inrAmount) => {
      if (locale.currency === 'INR') return Math.round(inrAmount);
      const converted = inrAmount * locale.fxRateFromInr;
      return converted >= 100 ? Math.round(converted / 10) * 10 : Math.max(10, Math.round(converted));
    },
    [locale.currency, locale.fxRateFromInr]
  );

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

  // Sync default budget when user logs in with a non-INR currency
  useEffect(() => {
    setForm((prev) => ({
      ...prev,
      budget: convertFromInr(20000),
    }));
  }, [convertFromInr]);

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

  const requireLoginFor = (actionLabel, mode = 'login') => {
    if (typeof onRequireAuth === 'function') {
      onRequireAuth(actionLabel, mode);
    } else {
      alert(`Please sign in or create an account to ${actionLabel}.`);
    }
  };

  const authHeaders = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`,
  };

  const fetchWatches = useCallback(async () => {
    if (!token) {
      setActiveWatches([]);
      return;
    }
    try {
      const res = await fetch(`${API_BASE}/watch-price`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        onLogout?.();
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
    if (!token) return;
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
    onLogout?.();
  };

  const handleFeatureSwitch = (featureKey, label) => {
    if (!isAuthenticated && featureKey !== 'compare') {
      requireLoginFor(`unlock ${label}`);
      return;
    }
    setActiveFeature(featureKey);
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
    if (!isAuthenticated) {
      requireLoginFor('use Live GPS local food & attraction radar');
      return;
    }
    if (!navigator.geolocation) {
      alert('Geolocation is not supported by your browser.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = `${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)}`;
        setNearbyForm((prev) => ({ ...prev, currentLocation: coords }));
      },
      () =>
        alert('Location permission denied. You can type any station, airport, or landmark manually.')
    );
  };

  const executeAgentQuery = async (prompt, criteria, displayTitle) => {
    if (!isAuthenticated) {
      requireLoginFor('search live fares, hotel deals, and AI trip plans');
      return;
    }

    const targetFeature = activeFeature;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          message: prompt,
          success_criteria: criteria,
          country: locale.country,
          currency: locale.currency,
        }),
      });
      if (res.status === 401) {
        onLogout?.();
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
    if (!isAuthenticated) {
      requireLoginFor(
        `compare live ${form.origin} → ${form.destination} fares and hotel deals in ${locale.currency}`
      );
      return;
    }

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

    const googleFlightsUrl = `https://www.google.com/travel/flights?q=${encodeURIComponent(
      `Flights from ${form.origin} to ${form.destination} on ${form.departDate}${
        isRoundTrip ? ` returning ${form.returnDate}` : ''
      }`
    )}`;

    const kkdayFlightUrl = buildTrackedPartnerUrl(
      `https://www.kkday.com/en-in/category/global/flights`,
      'compare_kkday_flights',
      locale.userId
    );

    const bookingHotelUrl = buildTrackedPartnerUrl(
      `https://www.booking.com/searchresults.html?ss=${encodeURIComponent(form.destination)}&checkin=${form.departDate}&checkout=${
        isRoundTrip ? form.returnDate : form.departDate
      }&group_adults=${form.adults}`,
      'compare_booking_hotels',
      locale.userId
    );

    const klookHotelUrl = buildTrackedPartnerUrl(
      `https://www.klook.com/search/result/?query=${encodeURIComponent(form.destination + ' hotels')}`,
      'compare_klook_hotels',
      locale.userId
    );

    if (activeFeature === 'compare') {
      const prompt = `Compare travel and hotel deals from ${form.origin} to ${form.destination} (${datePhrase}) for ${travelerSummary()} within a total budget of ${locale.currency} ${form.budget}.
STRICT URL RULE: Do NOT invent, modify, or shorten any URL. Only copy these exact verbatim Markdown links where relevant:
- [Search Flights on Google Flights](${googleFlightsUrl})
- [Flights & Bundles on KKday](${kkdayFlightUrl})
- [Compare Hotels on Booking.com](${bookingHotelUrl})
- [Compare Hotels on Klook](${klookHotelUrl})

Show: (1) Flight options (${isRoundTrip ? 'round-trip' : 'one-way'}) and Train fares in ${locale.currency} with the cheapest deals highlighted and flight booking links above, (2) Hotel comparisons using search_hotel_fares(..., currency="${locale.currency}") with verbatim tool URLs or the Booking.com/Klook links above, and (3) Total budget fit in ${locale.currency}. ${petNote} ${childNote}`;

      await executeAgentQuery(
        prompt,
        form.successCriteria,
        `${form.origin} → ${form.destination} (${isRoundTrip ? 'Round Trip' : 'One Way'} • ${travelerSummary()} • ${locale.currency})`
      );
    } else {
      const prompt = `Create a complete end-to-end AI travel & tour plan from ${form.origin} to ${form.destination} (${datePhrase}) for ${travelerSummary()} with a total budget of ${locale.currency} ${form.budget}. Include: (1) Best Flight & Train options in ${locale.currency} with verbatim booking links, (2) Best-deal Hotels in ${locale.currency} with verbatim klook_hotels_url, booking_com_url, and agoda_url links, (3) Day-by-day sightseeing itinerary with Klook, Tiqets, Kiwitaxi, Welcome Pickups, Localrent & Yesim links from get_trip_experiences_transfers_and_esim, and (4) Complete budget breakdown in ${locale.currency}. ${petNote} ${childNote}`;
      await executeAgentQuery(
        prompt,
        form.successCriteria,
        `Complete AI Trip Plan: ${form.origin} → ${form.destination} (${travelerSummary()} • ${locale.currency})`
      );
    }
  };

  const handleNearbySearch = async (e) => {
    e.preventDefault();
    if (!isAuthenticated) {
      requireLoginFor('discover nearby food spots, attractions & transit fares');
      return;
    }

    const radiusMeters = Math.max(1000, Number(nearbyForm.radiusKm || 10) * 1000);
    const focusText =
      nearbyForm.interest === 'food'
        ? 'famous local food spots, iconic eateries, and restaurants (focus on food_spots)'
        : nearbyForm.interest === 'attractions'
          ? 'top tourist attractions, heritage landmarks, and sightseeing spots (focus on tourist_attractions)'
          : 'both famous local food spots/restaurants AND popular tourist attractions';

    const prompt = `I am currently at "${nearbyForm.currentLocation}". Call discover_nearby_food_and_attractions(location="${nearbyForm.currentLocation}", radius_m=${radiusMeters}, currency="${locale.currency}") once to fetch ${focusText}. Present 4 to 6 places per requested category with: (1) Name & specialty, (2) Exact distance in km from "${nearbyForm.currentLocation}", (3) Estimated travel time and typical local auto/cab fare in ${locale.currency}, (4) Verbatim map_url & book_tickets_url links, and (5) Partner sightseeing/transfer/eSIM links.`;
    const criteria = `List nearby food spots and tourist attractions around ${nearbyForm.currentLocation} in ${locale.currency} with exact distance in km, travel time, and typical local transit fare for each spot.`;
    await executeAgentQuery(
      prompt,
      criteria,
      `Nearby Food & Attractions from ${nearbyForm.currentLocation} (${locale.currency})`
    );
  };

  const handleServiceAction = async (actionKey, endpoint, payload) => {
    if (!isAuthenticated) {
      requireLoginFor('activate email price alerts, send itineraries, or download PDFs');
      return;
    }

    setActionBusy(actionKey);
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify(payload),
      });
      if (res.status === 401) {
        onLogout?.();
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

  const partnerCards = useMemo(() => {
    const destEncoded = encodeURIComponent(form.destination || 'Lucknow');
    const searchEncoded = encodeURIComponent(`${form.destination || 'Lucknow'} tours`);
    return [
      {
        title: `Klook Hotels & Tours (${form.destination})`,
        badge: 'Instant Partner',
        desc: 'Compare verified stays, city passes, and guided tours with instant confirmation.',
        href: buildTrackedPartnerUrl(
          `https://www.klook.com/search/result/?query=${searchEncoded}`,
          'dashboard_klook',
          locale.userId
        ),
      },
      {
        title: `Tiqets Museums & Landmarks`,
        badge: 'Skip-the-Line',
        desc: 'Mobile tickets for palaces, heritage monuments, and cultural attractions.',
        href: buildTrackedPartnerUrl(
          `https://www.tiqets.com/en/search?q=${destEncoded}`,
          'dashboard_tiqets',
          locale.userId
        ),
      },
      {
        title: `Kiwitaxi & Welcome Pickups`,
        badge: 'Airport Transfers',
        desc: 'Pre-booked airport & railway station cabs with fixed fares and meet-and-greet.',
        href: buildTrackedPartnerUrl(
          `https://kiwitaxi.com/search?to=${destEncoded}`,
          'dashboard_kiwitaxi',
          locale.userId
        ),
      },
      {
        title: `Yesim International eSIM & Localrent`,
        badge: 'Connectivity & Cars',
        desc: 'Instant data eSIMs for international trips and zero-deposit local car rentals.',
        href: buildTrackedPartnerUrl(
          'https://yesim.app/',
          'dashboard_yesim',
          locale.userId
        ),
      },
    ];
  }, [form.destination, locale.userId]);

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
              Smart Travel, Food &amp; Tour Assistant
            </span>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <span className="hidden md:inline-flex items-center gap-1 text-[11px] font-bold bg-white/10 text-emerald-300 px-3 py-1 rounded-full border border-white/10">
              🌐 {locale.country} • {locale.currency} ({locale.currencySymbol.trim()})
            </span>

            {isAuthenticated ? (
              <>
                <button
                  type="button"
                  onClick={() => setShowWatchesModal(true)}
                  className="inline-flex items-center gap-1.5 text-xs bg-white/10 hover:bg-white/20 text-sky-200 px-3.5 py-1.5 rounded-full transition cursor-pointer"
                >
                  ✉️ Email Fare &amp; Hotel Alerts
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
              </>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => requireLoginFor('access your dashboard & saved fare alerts', 'login')}
                  className="text-xs font-semibold text-sky-200 hover:text-white px-3 py-1.5 rounded-lg hover:bg-white/10 transition cursor-pointer"
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => requireLoginFor('create a free VoyagerAI account', 'signup')}
                  className="text-xs font-bold bg-[#006CE4] hover:bg-[#0058BD] text-white px-4 py-2 rounded-full shadow-sm transition cursor-pointer"
                >
                  Create Free Account
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Active Email Price & Hotel Watches Modal */}
      {showWatchesModal && isAuthenticated && (
        <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl shadow-2xl max-w-lg w-full p-6 border border-slate-200">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div>
                <h3 className="text-base font-extrabold text-slate-900">
                  Active Email Price-Drop &amp; Hotel Watches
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
                  <strong>🔔 Email Price &amp; Hotel Alerts</strong> to start tracking.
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
                        {w.return_date ? ` to ${w.return_date}` : ' (One-Way)'} • Target Budget:{' '}
                        {locale.currencySymbol}
                        {Number(w.target_budget).toLocaleString()}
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
              Compare Fares, Explore Nearby &amp; Plan Your Entire Trip
            </h1>
            <p className="text-sky-200 text-xs sm:text-sm mt-2">
              Flights, Trains &amp; Hotels • Live Station Food &amp; Sightseeing Distances • Complete AI Tour Planner
            </p>
          </div>

          {/* 3 Core Feature Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-5">
            <button
              type="button"
              onClick={() => handleFeatureSwitch('compare', 'Best Fares & Stays')}
              className={`p-4 rounded-2xl text-left border transition cursor-pointer ${
                activeFeature === 'compare'
                  ? 'bg-white text-slate-900 border-white shadow-xl'
                  : 'bg-white/10 text-white border-white/15 hover:bg-white/15'
              }`}
            >
              <div className="text-xs font-extrabold uppercase tracking-wider text-[#006CE4]">
                Step 1 • Best Fares &amp; Stays
              </div>
              <div className="text-sm font-bold mt-0.5">✈️🚆 Flights, Trains &amp; Hotels</div>
              <div
                className={`text-[11px] mt-1 ${
                  activeFeature === 'compare' ? 'text-slate-500' : 'text-sky-200'
                }`}
              >
                One-way or round-trip deals + best booking links
              </div>
            </button>

            <button
              type="button"
              onClick={() => handleFeatureSwitch('nearby', 'On-Trip Explorer')}
              className={`p-4 rounded-2xl text-left border transition cursor-pointer ${
                activeFeature === 'nearby'
                  ? 'bg-white text-slate-900 border-white shadow-xl'
                  : 'bg-white/10 text-white border-white/15 hover:bg-white/15'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold uppercase tracking-wider text-emerald-500">
                  Step 2 • On-Trip Explorer
                </span>
                {!isAuthenticated && (
                  <span className="text-[10px] bg-white/15 px-2 py-0.5 rounded-full">
                    🔒 Sign In
                  </span>
                )}
              </div>
              <div className="text-sm font-bold mt-0.5">🍜📍 Nearby Food &amp; Tourist Spots</div>
              <div
                className={`text-[11px] mt-1 ${
                  activeFeature === 'nearby' ? 'text-slate-500' : 'text-sky-200'
                }`}
              >
                Distance &amp; travel time from your station or GPS
              </div>
            </button>

            <button
              type="button"
              onClick={() => handleFeatureSwitch('planner', 'End-to-End Concierge')}
              className={`p-4 rounded-2xl text-left border transition cursor-pointer ${
                activeFeature === 'planner'
                  ? 'bg-white text-slate-900 border-white shadow-xl'
                  : 'bg-white/10 text-white border-white/15 hover:bg-white/15'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold uppercase tracking-wider text-amber-400">
                  Step 3 • End-to-End Concierge
                </span>
                {!isAuthenticated && (
                  <span className="text-[10px] bg-white/15 px-2 py-0.5 rounded-full">
                    🔒 Sign In
                  </span>
                )}
              </div>
              <div className="text-sm font-bold mt-0.5">✨ Complete AI Trip + Email Alerts</div>
              <div
                className={`text-[11px] mt-1 ${
                  activeFeature === 'planner' ? 'text-slate-500' : 'text-sky-200'
                }`}
              >
                Full itinerary, email price-drop alerts &amp; PDF export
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
                      Explore Food &amp; Tourist Attractions Around You
                    </h2>
                    <p className="text-xs text-slate-500">
                      Enter any railway station, airport, hotel, or tap Live GPS to see exact distance &amp; travel time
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
                      <option value="both">🍜 + 🏛️ Food Spots &amp; Tourist Places</option>
                      <option value="food">🍜 Famous Local Food &amp; Restaurants</option>
                      <option value="attractions">🏛️ Popular Tourist Places &amp; Landmarks</option>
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
                            budget: convertFromInr(r.budgetInr),
                          }))
                        }
                        className="px-2.5 py-1 rounded-full bg-blue-50 text-[#006CE4] hover:bg-blue-100 font-semibold transition cursor-pointer"
                      >
                        {r.origin} → {r.destination}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Origin, Destination, Dates, Travelers & Budget */}
                <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-stretch">
                  <div className="md:col-span-2 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      From
                    </label>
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
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      To
                    </label>
                    <input
                      className="w-full bg-transparent font-extrabold text-sm text-slate-900 outline-none mt-1"
                      value={form.destination}
                      onChange={(e) => setForm({ ...form, destination: e.target.value })}
                      required
                    />
                  </div>

                  <div className="md:col-span-2 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      Departure
                    </label>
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
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      Return
                    </label>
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
                      Travelers &amp; Pets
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
                        ].map((item) => (
                          <div key={item.key} className="flex items-center justify-between">
                            <div>
                              <div className="text-xs font-bold text-slate-800">{item.label}</div>
                              <div className="text-[10px] text-slate-400">{item.sub}</div>
                            </div>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  setForm((f) => ({
                                    ...f,
                                    [item.key]: Math.max(item.min, f[item.key] - 1),
                                  }))
                                }
                                className="w-7 h-7 rounded-full border border-slate-300 text-xs font-bold hover:bg-slate-100 cursor-pointer"
                              >
                                -
                              </button>
                              <span className="w-4 text-center text-xs font-extrabold">
                                {form[item.key]}
                              </span>
                              <button
                                type="button"
                                onClick={() =>
                                  setForm((f) => ({ ...f, [item.key]: f[item.key] + 1 }))
                                }
                                className="w-7 h-7 rounded-full border border-slate-300 text-xs font-bold hover:bg-slate-100 cursor-pointer"
                              >
                                +
                              </button>
                            </div>
                          </div>
                        ))}
                        <button
                          type="button"
                          onClick={() => setShowTravelerPopover(false)}
                          className="w-full bg-[#006CE4] text-white text-xs font-bold py-2 rounded-xl cursor-pointer"
                        >
                          Done
                        </button>
                      </div>
                    )}
                  </div>

                  {/* Total Budget Input */}
                  <div className="md:col-span-1 border border-slate-200 hover:border-[#006CE4] rounded-2xl p-3 bg-slate-50/50">
                    <label className="block text-[11px] font-bold uppercase text-slate-400">
                      Budget ({locale.currencySymbol.trim()})
                    </label>
                    <input
                      type="number"
                      min={10}
                      step={locale.currency === 'INR' ? 500 : 25}
                      className="w-full bg-transparent font-extrabold text-xs text-slate-900 outline-none mt-1.5"
                      value={form.budget}
                      onChange={(e) => setForm({ ...form, budget: Number(e.target.value) })}
                      required
                    />
                  </div>
                </div>

                {/* Success Criteria / Preferences */}
                <div className="mt-4 pt-3 border-t border-slate-100">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <label className="text-[11px] font-bold uppercase text-slate-400">
                      Trip Preferences &amp; Evaluation Criteria
                    </label>
                    <div className="flex flex-wrap gap-1.5">
                      {CRITERIA_PRESETS.map((preset) => (
                        <button
                          key={preset}
                          type="button"
                          onClick={() => setForm({ ...form, successCriteria: preset })}
                          className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-100 hover:bg-blue-50 text-slate-600 hover:text-[#006CE4] transition cursor-pointer"
                        >
                          {preset}
                        </button>
                      ))}
                    </div>
                  </div>
                  <input
                    className="w-full border border-slate-200 rounded-xl px-3.5 py-2 text-xs text-slate-700 bg-slate-50/60 outline-none focus:border-[#006CE4]"
                    value={form.successCriteria}
                    onChange={(e) => setForm({ ...form, successCriteria: e.target.value })}
                  />
                </div>

                <div className="flex justify-center -mb-12 mt-5">
                  <button
                    type="submit"
                    disabled={loading}
                    className="bg-gradient-to-r from-[#006CE4] to-[#0052B4] hover:from-[#0058BD] hover:to-[#004294] text-white font-black text-base tracking-wide px-12 py-3.5 rounded-full shadow-xl shadow-blue-600/30 transition cursor-pointer"
                  >
                    {loading
                      ? 'SEARCHING LIVE FARES & STAYS...'
                      : activeFeature === 'compare'
                        ? `COMPARE FLIGHTS, TRAINS & HOTELS (${locale.currency})`
                        : `GENERATE COMPLETE AI TRIP PLAN (${locale.currency})`}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </section>

      {/* Results Area & Partner Booking Hub */}
      <main className="max-w-6xl mx-auto px-4 sm:px-6 pb-20 -mt-6 space-y-6">
        {resultMarkdown ? (
          <div className="bg-white rounded-3xl shadow-xl border border-slate-200/80 p-6 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-3 pb-4 mb-5 border-b border-slate-100">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-lg sm:text-xl font-black text-slate-900">{resultTitle}</h2>
                  {cacheHit && (
                    <span className="text-[10px] font-bold bg-sky-50 text-[#006CE4] border border-sky-200 px-2 py-0.5 rounded-full">
                      ⚡ Instant Cache
                    </span>
                  )}
                </div>
                {evaluationInfo && (
                  <p className="text-xs text-slate-500 mt-1">
                    <span
                      className={
                        evaluationInfo.met
                          ? 'text-emerald-600 font-bold'
                          : 'text-amber-600 font-bold'
                      }
                    >
                      {evaluationInfo.met ? '✓ Criteria Verified:' : '⚠ Note:'}
                    </span>{' '}
                    {evaluationInfo.feedback}
                  </p>
                )}
              </div>

              {/* Action Buttons: Watch Price, Email Itinerary, Download PDF */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={Boolean(actionBusy)}
                  onClick={() =>
                    handleServiceAction('watch', '/watch-price', {
                      origin: form.origin,
                      destination: form.destination,
                      depart_date: form.departDate,
                      return_date: tripType === 'round_trip' ? form.returnDate : null,
                      target_budget: form.budget,
                      preferences: form.successCriteria,
                    })
                  }
                  className="px-3.5 py-2 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 text-xs font-bold transition cursor-pointer"
                >
                  {actionBusy === 'watch' ? 'Activating...' : '🔔 Email Price & Hotel Alerts'}
                </button>
                <button
                  type="button"
                  disabled={Boolean(actionBusy)}
                  onClick={() =>
                    handleServiceAction('email', '/email-itinerary', {
                      origin: form.origin,
                      destination: form.destination,
                      itinerary_markdown: resultMarkdown,
                    })
                  }
                  className="px-3.5 py-2 rounded-xl bg-blue-50 hover:bg-blue-100 text-[#006CE4] border border-blue-200 text-xs font-bold transition cursor-pointer"
                >
                  {actionBusy === 'email' ? 'Sending...' : '📧 Email Plan'}
                </button>
                <button
                  type="button"
                  disabled={Boolean(actionBusy)}
                  onClick={() =>
                    handleServiceAction('pdf', '/download-pdf', {
                      origin: form.origin,
                      destination: form.destination,
                      itinerary_markdown: resultMarkdown,
                    })
                  }
                  className="px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold transition cursor-pointer"
                >
                  {actionBusy === 'pdf' ? 'Generating PDF...' : '📄 Download PDF'}
                </button>
              </div>
            </div>

            {activeFeature !== 'nearby' && (
  <div className="mb-5 p-4 rounded-2xl bg-slate-50 border border-slate-200/80 flex flex-wrap items-center gap-2">
    <span className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500 mr-1">
      Direct Verified Booking Links:
    </span>
    <a
      href={`https://www.google.com/travel/flights?q=${encodeURIComponent(
        `Flights from ${form.origin} to ${form.destination} on ${form.departDate}${
          tripType === 'round_trip' ? ` returning ${form.returnDate}` : ''
        }`
      )}`}
      target="_blank"
      rel="noopener noreferrer"
      className="px-3 py-1.5 rounded-lg bg-[#006CE4] hover:bg-[#0058BD] text-white text-xs font-bold no-underline transition"
    >
      ✈️ Google Flights ↗
    </a>
    <a
      href={buildTrackedPartnerUrl(
        `https://www.kkday.com/en-in/category/global/flights`,
        'bar_kkday_flights',
        locale.userId
      )}
      target="_blank"
      rel="noopener noreferrer"
      className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold no-underline transition"
    >
      🛫 KKday Flights ↗
    </a>
    <a
      href={buildTrackedPartnerUrl(
        `https://www.booking.com/searchresults.html?ss=${encodeURIComponent(
          form.destination
        )}&checkin=${form.departDate}&checkout=${
          tripType === 'round_trip' ? form.returnDate : form.departDate
        }&group_adults=${form.adults}`,
        'bar_booking_hotels',
        locale.userId
      )}
      target="_blank"
      rel="noopener noreferrer"
      className="px-3 py-1.5 rounded-lg bg-[#003580] hover:bg-[#00224f] text-white text-xs font-bold no-underline transition"
    >
      🏨 Booking.com Hotels ↗
    </a>
    <a
      href={buildTrackedPartnerUrl(
        `https://www.klook.com/search/result/?query=${encodeURIComponent(
          `${form.destination} hotels`
        )}`,
        'bar_klook_hotels',
        locale.userId
      )}
      target="_blank"
      rel="noopener noreferrer"
      className="px-3 py-1.5 rounded-lg bg-orange-500 hover:bg-orange-600 text-white text-xs font-bold no-underline transition"
    >
      🛏️ Klook Hotels ↗
    </a>
  </div>
)}

            <FormattedItinerary markdown={resultMarkdown} />
          </div>
        ) : (
          /* Public Preview Showcase before user runs a live AI search */
          <div className="bg-white rounded-3xl shadow-xl border border-slate-200/80 p-6 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-4 pb-5 mb-6 border-b border-slate-100">
              <div>
                <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#006CE4]">
                  Live Multi-Agent Travel Engine
                </span>
                <h2 className="text-lg sm:text-xl font-black text-slate-900 mt-0.5">
                  Sample Multi-Platform Comparison &amp; Instant Partner Deals
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Compare flights, trains, hotels, local sightseeing, airport cabs, and travel eSIMs in your home currency.
                </p>
              </div>
              {!isAuthenticated && (
                <button
                  type="button"
                  onClick={() =>
                    requireLoginFor(
                      'run live AI fare comparisons, save price-drop alerts, and export PDFs',
                      'signup'
                    )
                  }
                  className="px-5 py-2.5 rounded-full bg-[#006CE4] hover:bg-[#0058BD] text-white text-xs font-extrabold shadow-md transition cursor-pointer"
                >
                  Sign In / Sign Up to Run Live Search →
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80">
                <div className="text-xs font-extrabold text-[#006CE4]">
                  ✈️🚆 Multi-Modal Fare Radar
                </div>
                <div className="text-sm font-bold text-slate-900 mt-1">
                  Flights + Rail Fare Side-by-Side
                </div>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                  Automatically ranks nonstop &amp; connecting flights alongside train classes, highlighting the lowest total fare within your budget.
                </p>
              </div>

              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80">
                <div className="text-xs font-extrabold text-emerald-600">
                  🏨 Multi-OTA Hotel Matrix
                </div>
                <div className="text-sm font-bold text-slate-900 mt-1">
                  Klook, Booking.com &amp; Agoda Rates
                </div>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                  Checks breakfast inclusion, free-cancellation policies, and family/pet room rules with direct verified booking links.
                </p>
              </div>

              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80">
                <div className="text-xs font-extrabold text-amber-600">
                  🔔 24/7 Automated Price Watch
                </div>
                <div className="text-sm font-bold text-slate-900 mt-1">
                  Background Fare-Drop Alerts
                </div>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                  Monitors your saved routes every few hours and emails you immediately when airfares drop or matching stays open up.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Direct Partner Booking Shortcuts (Tracked via /go/book) */}
        <div className="bg-white rounded-3xl shadow-md border border-slate-200/80 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h3 className="text-sm font-extrabold text-slate-900">
                Direct Experiences, Transfers &amp; Connectivity for {form.destination}
              </h3>
              <p className="text-xs text-slate-500">
                Verified partner deals for sightseeing tours, skip-the-line attraction passes, airport cabs &amp; eSIMs
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {partnerCards.map((card) => (
              <a
                key={card.title}
                href={card.href}
                target="_blank"
                rel="noopener noreferrer"
                className="group p-4 rounded-2xl bg-slate-50 hover:bg-blue-50/70 border border-slate-200 hover:border-[#006CE4] transition flex flex-col justify-between no-underline"
              >
                <div>
                  <span className="inline-block text-[10px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded-full bg-blue-100 text-[#006CE4]">
                    {card.badge}
                  </span>
                  <div className="text-xs font-extrabold text-slate-900 group-hover:text-[#006CE4] mt-2">
                    {card.title}
                  </div>
                  <p className="text-[11px] text-slate-600 mt-1 leading-relaxed">{card.desc}</p>
                </div>
                <div className="mt-3 text-[11px] font-bold text-[#006CE4]">
                  Explore Deals ↗
                </div>
              </a>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}