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
    status.textContent = "Finding your location...";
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

document.documentElement.classList.add("js");
document.addEventListener("change", event => {
  if (event.target.matches("[data-autosubmit]")) event.target.form.requestSubmit();
});
document.addEventListener("click", event => {
  const menu = document.querySelector(".account-menu");
  if (menu && !menu.contains(event.target)) menu.open = false;
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    const menu = document.querySelector(".account-menu[open]");
    if (menu) { menu.open = false; menu.querySelector("summary").focus(); }
  }
});
document.addEventListener("submit", event => {
  const form = event.target;
  if (form.dataset.submitting) { event.preventDefault(); return; }
  form.dataset.submitting = "true";
  form.setAttribute("aria-busy", "true");
  if (event.submitter) event.submitter.classList.add("working");
});
window.addEventListener("pageshow", () => {
  document.querySelectorAll("[data-submitting]").forEach(form => {
    delete form.dataset.submitting; form.removeAttribute("aria-busy");
  });
  document.querySelectorAll(".working").forEach(button => button.classList.remove("working"));
});
document.addEventListener("error", event => {
  const img = event.target;
  if (img.tagName === "IMG") {
    const fallback = document.createElement("span");
    fallback.className = "image-fallback";
    fallback.textContent = "Photograph unavailable";
    img.replaceWith(fallback);
  }
}, true);
if (document.querySelector("#comparison-view")) {
  let busy = false;
  async function synchronize() {
    const current = document.querySelector("#comparison-view");
    if (busy || document.hidden || current.querySelector("[aria-busy=true]")) return;
    busy = true;
    try {
      const response = await fetch(location.href,{cache:"no-store"});
      if (!response.ok) return;
      const doc = new DOMParser().parseFromString(await response.text(),"text/html");
      const next = doc.querySelector("#comparison-view");
      if (!next || current.querySelector("[aria-busy=true]")) return;
      const table = current.querySelector("#comparison-data");
      const fresh = next.querySelector("#comparison-data");
      if (table && fresh && table.innerHTML !== fresh.innerHTML) table.replaceWith(fresh.cloneNode(true));
      if (!current.contains(document.activeElement) && current.innerHTML !== next.innerHTML) current.replaceWith(next);
    } catch { /* The last successfully rendered comparison remains available offline. */ }
    finally { busy = false; }
  }
  window.setInterval(synchronize, 6500);
  document.addEventListener("visibilitychange", synchronize);
  window.addEventListener("focus", synchronize);
}

document.addEventListener("click", event => {
  const chip = event.target.closest("[data-locality]");
  if (chip) {
    event.preventDefault();
    const field = chip.closest("form").elements.q;
    field.value = chip.dataset.locality;
    field.focus();
  }
});
