// ---------- login / tabs ----------
$("loginBtn").onclick = async () => {
  const b = $("loginBtn");
  b.disabled = true;
  try {
    const info = await api("/web/login", {
      username: $("u").value,
      password: $("p").value,
    });
    key = info.api_key;
    ls.set("visa_web_key", key);
    $("p").value = "";
    clear($("loginMsg"));
    render(info);
  } catch (e) {
    show($("loginMsg"), e.message, false);
  }
  b.disabled = false;
};
$("p").addEventListener("keydown", (e) => {
  if (e.key === "Enter") $("loginBtn").click();
});
$("logout").onclick = logout;
// Sáng / Tối / Theo máy: kept in this browser, also used by /web/stats and /web/huong-dan
function markTheme(choice) {
  document.querySelectorAll("[data-theme-set]").forEach((b) => {
    const on = b.dataset.themeSet === choice;
    b.classList.toggle("on", on);
    b.setAttribute("aria-pressed", on);
  });
}
markTheme(ls.get("visa_web_theme"));
$("theme").addEventListener("click", (e) => {
  const b = e.target.closest("[data-theme-set]");
  if (!b) return;
  ls.set("visa_web_theme", b.dataset.themeSet);
  applyTheme(b.dataset.themeSet);
  markTheme(b.dataset.themeSet);
});
window.addEventListener("storage", (e) => {
  if (e.key === "visa_web_theme" || e.key === null) markTheme(ls.get("visa_web_theme"));
});
const TABS = {
  tabStart: "startCard",
  tabRerun: "rerunCard",
  tabDelete: "deleteCard",
  tabCurl: "curlCard",
  tabCommit: "commitCard",
  tabAdmin: "adminCard",
  tabProfit: "profitCard",
  tabUsers: "usersCard",
};
Object.keys(TABS).forEach((tab) => {
  $(tab).onclick = () => {
    Object.entries(TABS).forEach(([t, card]) => {
      $(t).classList.toggle("on", t === tab);
      $(card).classList.toggle("hidden", t !== tab);
    });
    $("jobCard").classList.toggle(
      "hidden",
      tab !== "tabStart" || !ls.get("visa_web_job"),
    );
    document
      .querySelector("main")
      .classList.toggle("wide", ["tabAdmin", "tabProfit", "tabUsers", "tabCurl"].includes(tab));
    document
      .querySelector("main")
      .classList.toggle("curl", tab === "tabCurl");
    todoShow(tab === "tabStart"); // Nhắc việc: shown on the start tab only
    if (tab === "tabAdmin" && !adminLoaded) adminLoad();
    if (tab === "tabProfit" && !profitLoaded) profitLoad();
    if (tab === "tabUsers") usersLoad();
    if (tab === "tabCommit") commitLoad();
    if (tab === "tabDelete" && isAdmin) r2DelHistory();
  };
});
