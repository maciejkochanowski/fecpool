// Site constants, loaded by index.html. The worker receives them with its "init" message.
(function (global) {
  "use strict";
  global.FECPOOL_CONFIG = {
    PYODIDE_VERSION: "314.0.8",            // Python 3.14.2, NumPy 2.4.6, SciPy 1.18.0
    REPO_URL: "https://github.com/maciejkochanowski/fecpool",
    DOI: "10.5281/zenodo.24699361",
    MAX_FILE_BYTES: 1024 * 1024
  };
})(typeof window !== "undefined" ? window : self);
