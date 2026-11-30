/* Module Web Worker: starts Pyodide, installs the mcmaster-epg and fecpool wheels
   of this site and runs one request at a time through py/webbridge.py.
   A module worker is needed because Pyodide 314 refuses classic workers. */

const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]", "::1"];
let CONFIG = null;
let pyodide = null;
let queue = Promise.resolve();

function status(text, extra) {
  self.postMessage(Object.assign({ type: "status", text: text }, extra || {}));
}

function pyodideBase(requested) {
  // Development aid for the browser tests: a local copy of Pyodide, honoured on local hosts only.
  if (typeof requested === "string" && LOCAL_HOSTS.indexOf(self.location.hostname) !== -1 &&
      /^https?:\/\/[^\s]+\/$/.test(requested)) {
    return requested;
  }
  return "https://cdn.jsdelivr.net/pyodide/v" + CONFIG.PYODIDE_VERSION + "/full/";
}

async function fetchSite(path, kind) {
  const response = await fetch(new URL(path, self.location.href));
  if (!response.ok) throw new Error(path + ": HTTP " + response.status);
  if (kind === "json") return response.json();
  if (kind === "text") return response.text();
  return response.arrayBuffer();
}

async function sha256Hex(buffer) {
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest)).map(function (b) {
    return b.toString(16).padStart(2, "0");
  }).join("");
}

async function start(msg) {
  CONFIG = msg.config;
  const base = pyodideBase(msg.pyodideBase);
  status("Loading the Python runtime (Pyodide " + CONFIG.PYODIDE_VERSION + ")...");
  const { loadPyodide } = await import(base + "pyodide.mjs");
  const py = await loadPyodide({ indexURL: base });

  status("Loading NumPy and SciPy...");
  await py.loadPackage(["numpy", "scipy"]);

  status("Loading mcmaster-epg and fecpool...");
  const manifest = await fetchSite("../wheels/manifest.json", "json");
  const purelib = py.runPython("import sysconfig; sysconfig.get_path('purelib')");
  for (const wheel of manifest.wheels) {
    const buffer = await fetchSite("../wheels/" + wheel.file, "buffer");
    if (self.crypto && crypto.subtle && (await sha256Hex(buffer)) !== wheel.sha256) {
      throw new Error("the checksum of " + wheel.file + " does not match the manifest");
    }
    py.unpackArchive(buffer, "wheel", { extractDir: purelib });
  }

  const src = await fetchSite("../py/webbridge.py", "text");
  py.FS.mkdirTree("/webbridge");
  py.FS.writeFile("/webbridge/webbridge.py", src);
  py.runPython("import importlib, sys\nimportlib.invalidate_caches()\n" +
               "sys.path.insert(0, '/webbridge')\nimport webbridge");
  const versions = JSON.parse(py.runPython("webbridge.versions()"));
  const expected = manifest.wheels.find(function (w) { return w.name === "fecpool"; }).version;
  if (versions.fecpool !== expected) {
    throw new Error("fecpool reports version " + versions.fecpool + " but " + expected + " was expected");
  }
  versions.pyodide = py.version;
  pyodide = py;
  status("ready", { ready: true, versions: versions });
}

function runRequest(msg) {
  let result;
  try {
    pyodide.globals.set("_req", JSON.stringify({ argv: msg.argv, profile: msg.profile }));
    result = JSON.parse(pyodide.runPython("webbridge.handle(_req)"));
  } catch (e) {
    result = { exit: 1, result: null, text: "", error: String(e && e.message ? e.message : e) };
  }
  self.postMessage({ id: msg.id, type: "result", result: result });
}

self.onmessage = function (event) {
  const msg = event.data;
  queue = queue.then(async function () {
    if (msg.type === "init") {
      try {
        await start(msg);
      } catch (e) {
        self.postMessage({ type: "fatal", message: String(e && e.message ? e.message : e) });
      }
    } else if (!pyodide) {
      self.postMessage({ id: msg.id, type: "result",
                         result: { exit: 1, result: null, text: "", error: "The Python engine is not running." } });
    } else {
      runRequest(msg);
    }
  });
};
