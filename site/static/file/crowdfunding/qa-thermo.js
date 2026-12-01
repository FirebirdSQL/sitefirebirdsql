/* Small banner "Firebird QA crowdfunding" with a thermometer.
   Usage on any page:
     <div class="qa-thermo"></div>
     <script src="/file/crowdfunding/qa-thermo.js"></script>
   To update the amount, change RAISED (US dollars) and UPDATED below. */
(function () {
  var RAISED = 1058, GOAL = 20000;
  var UPDATED = "December 1, 2026";            // date of the RAISED figure
  var LINK = "https://store.firebirdsql.org/p/donate-as-much-as-you-want-eur/";

  var css = ""
    + ".qa-thermo{max-width:520px;margin:16px 0 22px}"
    + ".qa-thermo a.qt-card{display:block;padding:9px 14px 10px;border:2px solid #2e6474;border-radius:8px;"
    + "background:#fff;color:#222;text-decoration:none;font-family:Roboto,'Segoe UI',Arial,sans-serif;line-height:1.25}"
    + ".qa-thermo a.qt-card:hover{box-shadow:0 2px 8px rgba(46,100,116,.25)}"
    + ".qt-top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;column-gap:10px;margin:0 0 2px}"
    + ".qt-label{font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#2e6474}"
    + ".qt-date{font-size:11px;color:#777}"
    + ".qt-head{display:flex;flex-wrap:wrap;align-items:baseline;column-gap:8px;margin:0 0 4px}"
    + ".qt-raised{font-size:21px;font-weight:900;color:#2e6474}"
    + ".qt-of{font-size:13px;color:#333}.qt-of b{color:#222}"
    + ".qt-meter{position:relative;height:26px}"
    + ".qt-bulb{position:absolute;left:0;top:0;width:26px;height:26px;border-radius:50%;box-sizing:border-box;z-index:2;"
    + "border:2px solid #2e6474;background:radial-gradient(circle at 35% 35%,#ff6a3d,#f41b0b 60%,#c81407);"
    + "color:#fff;font-size:9px;font-weight:700;display:flex;align-items:center;justify-content:center}"
    + ".qt-tube{position:absolute;left:19px;right:0;top:6px;height:14px;box-sizing:border-box;overflow:hidden;"
    + "border:2px solid #2e6474;border-left:0;border-radius:0 7px 7px 0;background:#eef1f3}"
    + ".qt-fill{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#f41b0b,#f4bf0f)}"
    + ".qt-ticks{position:relative;height:14px;margin:1px 0 0 26px;font-size:10px;color:#777}"
    + ".qt-ticks span{position:absolute;top:0;transform:translateX(-50%)}"
    + ".qt-foot{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:6px;margin-top:4px;font-size:12.5px}"
    + ".qt-btn{display:inline-block;padding:3px 12px;border-radius:12px;background:#2e6474;color:#fff;font-weight:700;font-size:12.5px}"
    + ".qa-thermo a.qt-card:hover .qt-btn{background:#24505d}";

  function usd(n) { return "US$" + n.toLocaleString("en-US"); }

  function render(box) {
    var share = Math.min(RAISED / GOAL, 1), pct = Math.round(share * 100);
    var ticks = "";
    for (var i = 0; i <= 4; i++)
      ticks += '<span style="left:' + (i * 25) + '%">' + (i ? "$" + GOAL * i / 4000 + "k" : "$0") + "</span>";
    box.innerHTML =
      '<a class="qt-card" href="' + LINK + '" target="_blank" rel="noopener"'
      + ' aria-label="' + usd(RAISED) + " raised of " + usd(GOAL) + '. Donate at store.firebirdsql.org">'
      + '<div class="qt-top"><span class="qt-label">Firebird QA crowdfunding</span>'
      + '<span class="qt-date">Last update: ' + UPDATED + "</span></div>"
      + '<div class="qt-head"><span class="qt-raised">' + usd(RAISED) + "</span>"
      + '<span class="qt-of">raised of <b>' + usd(GOAL) + "</b> goal for 6 months</span></div>"
      + '<div class="qt-meter"><div class="qt-tube"><div class="qt-fill"></div></div>'
      + '<div class="qt-bulb">' + pct + "%</div></div>"
      + '<div class="qt-ticks">' + ticks + "</div>"
      + '<div class="qt-foot"><span>Donate any amount at <b>store.firebirdsql.org</b></span>'
      + '<span class="qt-btn">Donate</span></div></a>';
    // The fill starts under the bulb (7px), so a small amount is still visible.
    box.querySelector(".qt-fill").style.width = "calc(7px + (100% - 7px) * " + share + ")";
  }

  var st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);
  var boxes = document.querySelectorAll(".qa-thermo");
  for (var i = 0; i < boxes.length; i++) render(boxes[i]);
})();
