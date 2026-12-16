/* Light / dark theme. Follows the phone's setting until the user picks one with the header button.
   Loaded in <head> so the first paint already has the right colours. */
(function () {
  var KEY = "fatin-theme";
  var root = document.documentElement;
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function systemDark() { return !!(mq && mq.matches); }
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }

  function apply() {
    var t = stored();
    if (t === "light" || t === "dark") root.setAttribute("data-theme", t);
    else root.removeAttribute("data-theme");
    var dark = t ? t === "dark" : systemDark();
    if (dark) root.setAttribute("data-dark", ""); else root.removeAttribute("data-dark");
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", dark ? "#141716" : "#e8edea");
    if (window.FatinAndroid && window.FatinAndroid.setDarkBars) {
      try { window.FatinAndroid.setDarkBars(dark); } catch (e) {}
    }
    return dark;
  }

  window.FatinTheme = {
    isDark: function () { return root.hasAttribute("data-dark"); },
    toggle: function () {
      var next = root.hasAttribute("data-dark") ? "light" : "dark";
      try {
        // Picking the same as the phone's setting means "follow the phone" again.
        if ((next === "dark") === systemDark()) localStorage.removeItem(KEY);
        else localStorage.setItem(KEY, next);
      } catch (e) {}
      return apply();
    },
  };
  if (mq) {
    if (mq.addEventListener) mq.addEventListener("change", apply);
    else if (mq.addListener) mq.addListener(apply);
  }
  apply();
})();
