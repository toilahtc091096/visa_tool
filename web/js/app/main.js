(async () => {
  if (!key) {
    logout();
    return;
  }
  try {
    render(await api("/web/me"));
  } catch (e) {
    logout();
  }
})();
