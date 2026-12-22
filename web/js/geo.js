const MeshGeo = (() => {
  const WGS84 = { a: 6378137, f: 1 / 298.257223563 };
  const CLARKE = { a: 6378249.2, b: 6356515.0 };
  const LAMBERT_IIE = {
    n: 0.7289686274,
    c: 11745793.39,
    xs: 600000,
    ys: 8199695.768,
    lon0: ((2 + 20 / 60 + 14.025 / 3600) * Math.PI) / 180,
  };
  const DFCI_X = "ABCDEFGHKLMN";
  const DFCI_Y = "BCDEFGHKLMN";
  const DFCI_20 = "02468";
  const DFCI_2KM_X = "ABCDEFGHKL";

  function eccentricity(ellipsoid) {
    const b = ellipsoid.b ?? ellipsoid.a * (1 - ellipsoid.f);
    return Math.sqrt(1 - (b * b) / (ellipsoid.a * ellipsoid.a));
  }

  function toRad(deg) {
    return (deg * Math.PI) / 180;
  }

  function toDeg(rad) {
    return (rad * 180) / Math.PI;
  }

  function geoToCart(lat, lon, ellipsoid) {
    const e2 = eccentricity(ellipsoid) ** 2;
    const phi = toRad(lat);
    const lambda = toRad(lon);
    const n = ellipsoid.a / Math.sqrt(1 - e2 * Math.sin(phi) ** 2);
    return {
      x: n * Math.cos(phi) * Math.cos(lambda),
      y: n * Math.cos(phi) * Math.sin(lambda),
      z: n * (1 - e2) * Math.sin(phi),
    };
  }

  function cartToGeo(x, y, z, ellipsoid) {
    const e2 = eccentricity(ellipsoid) ** 2;
    const p = Math.hypot(x, y);
    let lat = Math.atan2(z, p * (1 - e2));
    for (let i = 0; i < 8; i += 1) {
      const n = ellipsoid.a / Math.sqrt(1 - e2 * Math.sin(lat) ** 2);
      lat = Math.atan2(z + e2 * n * Math.sin(lat), p);
    }
    return { lat: toDeg(lat), lon: toDeg(Math.atan2(y, x)) };
  }

  function wgs84ToNtf(lat, lon) {
    const cart = geoToCart(lat, lon, WGS84);
    return cartToGeo(cart.x + 168, cart.y + 60, cart.z - 320, CLARKE);
  }

  function isometricLatitude(lat, e) {
    const phi = toRad(lat);
    const sin = Math.sin(phi);
    return Math.log(Math.tan(Math.PI / 4 + phi / 2) * ((1 - e * sin) / (1 + e * sin)) ** (e / 2));
  }

  function lambertIIe(lat, lon) {
    const ntf = wgs84ToNtf(lat, lon);
    const e = eccentricity(CLARKE);
    const L = isometricLatitude(ntf.lat, e);
    const gamma = LAMBERT_IIE.n * (toRad(ntf.lon) - LAMBERT_IIE.lon0);
    const r = LAMBERT_IIE.c * Math.exp(-LAMBERT_IIE.n * L);
    return {
      x: LAMBERT_IIE.xs + r * Math.sin(gamma),
      y: LAMBERT_IIE.ys - r * Math.cos(gamma),
    };
  }

  function formatDms(value, positive, negative) {
    const hemi = value >= 0 ? positive : negative;
    const abs = Math.abs(value);
    let deg = Math.floor(abs);
    let minutesTotal = (abs - deg) * 60;
    let min = Math.floor(minutesTotal);
    let sec = (minutesTotal - min) * 60;
    if (sec >= 59.995) {
      sec = 0;
      min += 1;
    }
    if (min >= 60) {
      min = 0;
      deg += 1;
    }
    return `${deg}°${String(min).padStart(2, "0")}'${sec.toFixed(1).padStart(4, "0")}" ${hemi}`;
  }

  function formatDecimal(lat, lon) {
    const ns = lat >= 0 ? "N" : "S";
    const ew = lon >= 0 ? "E" : "O";
    return `${Math.abs(lat).toFixed(5)}° ${ns}  ${Math.abs(lon).toFixed(5)}° ${ew}`;
  }

  function utmZone(lat, lon) {
    let zone = Math.floor((lon + 180) / 6) + 1;
    if (lat >= 56 && lat < 64 && lon >= 3 && lon < 12) zone = 32;
    if (lat >= 72 && lat < 84) {
      if (lon >= 0 && lon < 9) zone = 31;
      else if (lon >= 9 && lon < 21) zone = 33;
      else if (lon >= 21 && lon < 33) zone = 35;
      else if (lon >= 33 && lon < 42) zone = 37;
    }
    return zone;
  }

  function utmLetter(lat) {
    if (lat < -80 || lat > 84) return "";
    return "CDEFGHJKLMNPQRSTUVWX"[Math.floor((lat + 80) / 8)] || "";
  }

  function formatUtm(lat, lon) {
    if (lat < -80 || lat > 84) return "hors zone";
    const zone = utmZone(lat, lon);
    const letter = utmLetter(lat);
    const a = WGS84.a;
    const e2 = eccentricity(WGS84) ** 2;
    const ep2 = e2 / (1 - e2);
    const k0 = 0.9996;
    const phi = toRad(lat);
    const lambda = toRad(lon);
    const lambda0 = toRad((zone - 1) * 6 - 180 + 3);
    const n = a / Math.sqrt(1 - e2 * Math.sin(phi) ** 2);
    const t = Math.tan(phi) ** 2;
    const c = ep2 * Math.cos(phi) ** 2;
    const A = Math.cos(phi) * (lambda - lambda0);
    const m = a * (
      (1 - e2 / 4 - (3 * e2 ** 2) / 64 - (5 * e2 ** 3) / 256) * phi
      - ((3 * e2) / 8 + (3 * e2 ** 2) / 32 + (45 * e2 ** 3) / 1024) * Math.sin(2 * phi)
      + ((15 * e2 ** 2) / 256 + (45 * e2 ** 3) / 1024) * Math.sin(4 * phi)
      - ((35 * e2 ** 3) / 3072) * Math.sin(6 * phi)
    );
    const easting = k0 * n * (
      A
      + ((1 - t + c) * A ** 3) / 6
      + ((5 - 18 * t + t ** 2 + 72 * c - 58 * ep2) * A ** 5) / 120
    ) + 500000;
    let northing = k0 * (
      m
      + n * Math.tan(phi) * (
        (A ** 2) / 2
        + ((5 - t + 9 * c + 4 * c ** 2) * A ** 4) / 24
        + ((61 - 58 * t + t ** 2 + 600 * c - 330 * ep2) * A ** 6) / 720
      )
    );
    if (lat < 0) northing += 10000000;
    return `${zone}${letter} ${Math.round(easting)} ${Math.round(northing)}`;
  }

  function formatLocator(lat, lon) {
    if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return "—";
    let x = lon + 180;
    let y = lat + 90;
    const chars = [];
    const steps = [20, 10, 2, 1, 2 / 24, 1 / 24, 2 / 240, 1 / 240];
    const alphas = [true, true, false, false, true, true, false, false];
    for (let i = 0; i < 8; i += 1) {
      const step = steps[i];
      const value = i % 2 === 0 ? x : y;
      const index = Math.min(alphas[i] ? 17 : 9, Math.floor(value / step));
      chars.push(alphas[i] ? String.fromCharCode(65 + index) : String(index));
      if (i % 2 === 0) x -= index * step;
      else y -= index * step;
    }
    return chars.join("");
  }

  function formatDfci(lat, lon) {
    const point = lambertIIe(lat, lon);
    const x0 = point.x;
    const y0 = point.y - 1600000;
    const ix = Math.floor(x0 / 100000);
    const iy = Math.floor(y0 / 100000);
    if (ix < 0 || iy < 0 || ix >= DFCI_X.length || iy >= DFCI_Y.length) return "hors zone";
    let x = x0 - ix * 100000;
    let y = y0 - iy * 100000;
    const x20 = Math.floor(x / 20000);
    const y20 = Math.floor(y / 20000);
    if (x20 > 4 || y20 > 4) return "hors zone";
    x -= x20 * 20000;
    y -= y20 * 20000;
    const x2 = Math.floor(x / 2000);
    const y2 = Math.floor(y / 2000);
    if (x2 > 9 || y2 > 9) return "hors zone";
    x -= x2 * 2000;
    y -= y2 * 2000;
    let zone = "5";
    if (!(x > 500 && x < 1500 && y > 500 && y < 1500)) {
      zone = x < 1000 ? (y < 1000 ? "4" : "1") : (y < 1000 ? "3" : "2");
    }
    return `${DFCI_X[ix]}${DFCI_Y[iy]}${DFCI_20[x20]}${DFCI_20[y20]}${DFCI_2KM_X[x2]}${y2}.${zone}`;
  }

  function formatCursor(lat, lon) {
    return {
      dms: `${formatDms(lat, "N", "S")}  ${formatDms(lon, "E", "O")}`,
      decimal: formatDecimal(lat, lon),
      utm: formatUtm(lat, lon),
      locator: formatLocator(lat, lon),
      dfci: formatDfci(lat, lon),
    };
  }

  return { formatCursor, formatDfci, formatLocator, formatUtm, lambertIIe };
})();
