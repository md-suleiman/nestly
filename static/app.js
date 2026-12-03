document.addEventListener("click", (e) => {
  const tab = e.target.closest("[data-tab]");
  if (tab)
    document.querySelectorAll("[data-tab]").forEach((item) => {
      const chosen = item === tab;
      item.classList.toggle("selected", chosen);
      item.setAttribute("aria-pressed", String(chosen));
      document.getElementById(item.dataset.tab).hidden = !chosen;
    });
  const near = e.target.closest("[data-near]");
  if (near) {
    const form = near.form,
      status = document.querySelector("#geostatus");
    const fail = () => {
      status.textContent =
        "Location unavailable. Choose a distance origin in the filters.";
      form.querySelector("details").open = true;
    };
    if (!navigator.geolocation) {
      fail();
      return;
    }
    status.textContent = "Finding your location…";
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        form.elements.lat.value = pos.coords.latitude;
        form.elements.lon.value = pos.coords.longitude;
        form.elements.sort.value = "distance";
        form.requestSubmit();
      },
      fail,
      { timeout: 10000 },
    );
  }
});
document.querySelector("[name=origin]")?.addEventListener("change", (e) => {
  e.target.form.elements.lat.value = "";
  e.target.form.elements.lon.value = "";
});
